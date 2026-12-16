#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""MOCKTRON's DSP code (mocktron.asm) and the ColdFire's tables (mk_tables.h), from the design here.

    python3 gen.py

The design (shared with test/run.py, the reference):
  LOW CUT  12 dB/oct: two one-pole high-passes (x - LP(x)), OFF or 20..300 Hz (-3 dB there)
  LOW      a first-order low shelf at 100 Hz: x + (A - 1) LP(x), -12..+12 dB in 0.2 dB
  HIGH     a first-order high shelf at 8 kHz: x + (A - 1) (x - LP(x)), -12..+12 dB in 0.2 dB
  Every filter is a one-pole low-pass s += k (x - s), k in (0, 1), its state kept to 48 bits: stable
  whatever its k, and quiet at 20 Hz (build 20's biquads ran away on the unit as LOW CUT came in).
  DRIVE    z = gd*v + b, clamped to +-1, S(z) = z - z^3/3, out = (S(z) - S(b)) * M, then a 10 Hz DC
           blocker; gd 0.5..6, b (asymmetry: even harmonics) 0..0.12, M matching a -13 dBFS RMS sine's level
  GAIN     -12..+12 dB in 0.2 dB
  SAFETY   OFF or a ceiling c, -12.0..0.0 dB in 0.1 dB: unchanged below k = c - 3 dB, then
           k + t - t^2 / (4 (c - k)) (t = |v| - k) up to t = 2 (c - k), c above. The light: any sample over k.
The chain runs at a quarter of full scale (12 dB of headroom) until GAIN.
"""
import math, pathlib
HERE = pathlib.Path(__file__).resolve().parent
FS = 44100.0

# ---- the knobs ------------------------------------------------------------------------------
def lc_hz(v):  return 0 if v <= 0 else 20.0 * 15.0 ** ((min(v, 127) - 1) / 126.0)
def db_of(v):  return (max(4, min(124, v)) - 64) * 0.2          # LOW, HIGH, GAIN: 64 = 0 dB
def ceil_db(v): return None if v <= 0 else -12.0 + 0.1 * (min(v, 121) - 1)
def drive_gd(v): return 0.5 * 12.0 ** ((v - 1) / 126.0)
def drive_bias(v): return 0.12 * v / 127.0
DEF = dict(lc=0, low=64, high=64, drive=0, gain=64, safety=111)  # SAFETY -1.0 dB

# ---- the filters ------------------------------------------------------------------------------
SEC = 1 / math.sqrt(math.sqrt(2) - 1)             # two one-pole HPs at fc / SEC: -3 dB at fc
def kof(f): return 1 - math.exp(-2 * math.pi * f / FS)
def f24(x):                                       # a fraction as a 24-bit word
    v = int(round(x * (1 << 23)))
    return max(-(1 << 23), min((1 << 23) - 1, v)) & 0xffffff
def filt_words(lc, lo, hi):
    """The filters' five 24-bit words: K_LC x 32, K_LO, G_LO / 4, K_HI, G_HI / 4. (Build 21 sent K_LC
    itself: below 2^-7, LO CUT under 85 Hz, the unit went silent, though neither emulator did.)"""
    klc = 32 * kof(lc_hz(lc) / SEC) if lc else 0.0   # sent x 32 (the DSP takes (x - s) / 32): never below 2^-7
    glo = 10 ** (db_of(lo) / 20) - 1; ghi = 10 ** (db_of(hi) / 20) - 1
    return [f24(klc), f24(kof(100.0)), f24(glo / 4), f24(kof(8000.0)), f24(ghi / 4)]

def w2f(w): return ((w ^ 0x800000) - 0x800000) / 2 ** 23

def resp_db(lc, lo, hi, f):
    import cmath
    z1 = cmath.exp(-1j * 2 * math.pi * f / FS)
    lp = lambda k: k / (1 - (1 - k) * z1)
    w = [w2f(x) for x in filt_words(lc, lo, hi)]
    h = 1.0
    if lc:
        h *= (1 - lp(w[0] / 32)) ** 2
    h *= 1 + 4 * w[2] * lp(w[1])
    h *= 1 + 4 * w[4] * (1 - lp(w[3]))
    return 20 * math.log10(max(abs(h), 1e-6))

# ---- DRIVE ------------------------------------------------------------------------------------
def S(z): z = max(-1.0, min(1.0, z)); return z - z ** 3 / 3

def drive_params(v):
    """(G as Gm 2^k, IG = M / 4, b, S(b)) in the chain's quarter scale: z = G s + b, out = (S(z) - S(b)) IG."""
    gd, b = drive_gd(v), drive_bias(v)
    n = 2048; amp = 0.3
    xs = [amp * math.sin(2 * math.pi * i / n) for i in range(n)]
    ys = [S(gd * x + b) - S(b) for x in xs]
    mean = sum(ys) / n
    rms_in = amp / math.sqrt(2); rms_out = math.sqrt(sum((y - mean) ** 2 for y in ys) / n)
    M = rms_in / rms_out
    G = 4 * gd
    k = math.floor(math.log2(G)) + 1; Gm = G / 2 ** k
    return Gm, k, M / 4, b, S(b)

# ---- SAFETY ------------------------------------------------------------------------------------
def safety_params(v):
    c = min(10 ** (ceil_db(v) / 20), 0.99997)
    k = c * 10 ** (-3 / 20)
    return c, k, 1 / (4 * (c - k)) / 4            # c, k, q / 4

def u16(x): return max(0, min(65535, int(round(x * 65536))))
def s16(x): return int(round(x * 32768)) & 0xffff

# ---- the curve: each control's response, 64 points from 20 Hz to 20 kHz, in half dB ----------
NPT = 64
def fpt(i): return 20.0 * 1000.0 ** (i / (NPT - 1))
def curve(s, v):
    a = dict(lc=0, lo=64, hi=64); a[("lc", "lo", "hi")[s]] = v
    return [max(-60, min(60, int(round(2 * resp_db(a["lc"], a["lo"], a["hi"], fpt(i)))))) for i in range(NPT)]

# ---- the DSP code -------------------------------------------------------------------------------
YB = 0x0C00                     # Y: L's block $c00..$c3f, R's $c40..$c7f
LB, RB = YB, YB + 0x40
O = {}
def blk(names, at):
    for i, n in enumerate(names.split()):
        O[n] = at + i
blk("KLC KLO GLO KHI GHI LCON", 0)
blk("S1H S1L S2H S2L SLH SLL SHH SHL", 8)              # the four low-passes' states, 48 bits each
blk("DCX DCY GM GSH BIAS SB IG OG4 CEIL KNEE Q4 W2 DRV SAF CLIP TMP X", 0x10)
blk("SV7 MAGIC", 0x3c)
blk("MUG", 0x30)                                    # MASHUP's share now (each block)
blk("MUD", 0x31)                                    # its step a sample
blk("MUN", 0x32)                                    # this frame's end (RB)
assert max(O.values()) < 0x40
MAGIC = 0x4D4B55
R_DC = f24(1 - 2 * math.pi * 10 / FS)

def y(n, neg=False):                             # y:(r7 + offset); neg: the L block's copy from RB
    d = O[n] - (0x40 if neg else 0)
    return "y:(r7%s$%x)" % ("-" if d < 0 else "+", abs(d))

def lp(k, sh, sl, sc=0):
    """b = x (and y(X) = x): a = the low-pass's new state (48 bits), kept; b = x - it. sc: k is sent
    x 2^sc, so (x - s) is taken / 2^sc first."""
    return f"""        move    {y(sh)},a
        move    {y(sl)},a0
        sub     a,b                     ; x - s
""" + (f"        asr     #${sc:x},b,b\n" if sc else "") + f"""        move    b,x1
        move    {y(k)},x0
        mac     x1,x0,a                 ; s + k (x - s)
        move    a,{y(sh)}
        move    a0,{y(sl)}
        move    {y('X')},b
        sub     a,b                     ; x - s'
"""

def both(n):                                      # a1 into L's and R's copies (r7 = RB)
    return f"        move    a1,{y(n, True)}\n        move    a1,{y(n)}\n"

def chk():
    """b = the sum of halfwords $38..$3f, low byte; compared with the header's (x1); bne mk_dxQ."""
    out = "        clr     b\n"
    for h in range(0x38, 0x40):
        out += f"        move    x:(r0+${h:x}),a\n        and     #>$00ffff,a\n        add     a,b\n"
    out += """        tfr     b,a     a,y0
        and     #>$0000ff,a
        move    a1,x0
        move    x1,a
        and     #>$0000ff,a
        cmp     x0,a
        bne     mk_dxQ
"""
    return out

def asm():
    body = f"""; ---------------------------------------------------------------------------
; MOCKTRON for Octatrack: a master stage on MAIN, payload A (core 0). By Robbie.
; GENERATED by gen.py. Edit gen.py.
;
; Hook P:$2d5 (`move x:>$206,r0`): core 0 has just mixed the frame's 16 samples into the ring at
; x:$203 (8 words a sample: cue L, cue R, MAIN L, MAIN R, ...). Each MAIN sample goes through LOW CUT,
; LOW, HIGH, DRIVE, GAIN and SAFETY and back, so the main outs, the recorders, USB and the cue's MAIN
; share all hear it.
;
; The ColdFire's message, halfwords $37..$3f of the level page (x:$205), the two in turn; $37 is
; $4000 | kind << 12 | flags << 8 | the low byte of the sum of $38..$3f (else the message is dropped):
;   kind 0, flag 0 LOW CUT on: K_LC, K_LO, G_LO/4, K_HI, G_HI/4, 24-bit: $38..$3c their high 16 bits,
;           $3d..$3f their low bytes, two to a halfword, high first
;   kind 1, flags k << 1 | DRV: $38 Gm, $39 IG, $3a b, $3b S(b), $3c OG4, $3d c (0: SAFETY off), $3e k,
;           $3f q/4 (fractions of 65536, b and S(b) of 32768)
; Y: L's block ${LB:x}, R's ${RB:x} (each channel's copy of the parameters, its state); r7 the block.
; Free at P:$2d5: r0 n0 r1 n1 and the data ALU; m0 and m7 are $ffffff.
; ---------------------------------------------------------------------------

mk_mainQ:
        move    r7,a
        move    #>${RB:x},r7
        nop
        nop
        move    a,{y('SV7')}
        move    {y('MAGIC')},a
        move    #>${MAGIC:x},x0
        cmp     x0,a
        beq     mk_go1Q
        bsr     mk_initQ
mk_go1Q:
; ---- MASHUP's block (modules/mashup): the ColdFire's, at this frame's bank + $320: halfword 0 the share
; g (0..$7fff), then 16 x (L, R), each a sample's top 16 bits. Blended into each sample as MOCKTRON
; writes it, so it reaches the outputs in time (build 26 blended after the pack: too late for the
; first L, a ring at the frame rate on the left). The live samples go back in the block's place, and
; mk_pubQ packs them again for the read-back, so the ring, the recorders and USB keep the live mix.
        move    x:>$207,a
        add     #>$000320,a
        move    a,r1
        nop
        nop
        move    x:(r1)+,a
        and     #>$00ffff,a
        asl     #$8,a,a
        move    a1,{y('MUN')}           ; g, this frame's end
        move    {y('MUG')},b
        sub     b,a
        asr     #$4,a,a
        move    a1,{y('MUD')}           ; its step a sample, both channels
        move    a1,{y('MUD', True)}
        move    x:>$203,r0
        move    #$7,n0
        nop
        move    (r0)+
        move    (r0)+                   ; ring + 2: MAIN L of sample 0
        do      #<$10,>mk_frQ
        move    #>${LB:x},r7
        move    x:(r0),a
        nop
        bsr     mk_chQ
        move    a,x0                    ; live, as the ring would have it
        move    {y('MUG')},b
        move    {y('MUD')},x1
        add     x1,b
        move    b,{y('MUG')}
        move    b,x1                    ; MASHUP's share g, ramped a sample
        move    x:(r1),a                ; MASHUP's sample (the host port's high byte stale)
        asl     #$8,a,a
        move    a1,y1
        move    x0,x:(r1)+              ; the live sample kept, for the pack (mk_pubQ)
        mpy     -x1,x0,a
        add     x0,a
        mac     y1,x1,a                 ; live + g (in - live)
        move    a,x:(r0)+
        move    #>${RB:x},r7
        move    x:(r0),a
        nop
        bsr     mk_chQ
        move    a,x0                    ; live, as the ring would have it
        move    {y('MUG')},b
        move    {y('MUD')},x1
        add     x1,b
        move    b,{y('MUG')}
        move    b,x1                    ; MASHUP's share g, ramped a sample
        move    x:(r1),a                ; MASHUP's sample (the host port's high byte stale)
        asl     #$8,a,a
        move    a1,y1
        move    x0,x:(r1)+              ; the live sample kept, for the pack (mk_pubQ)
        mpy     -x1,x0,a
        add     x0,a
        mac     y1,x1,a                 ; live + g (in - live)
        move    a,x:(r0)+n0
mk_frQ:
        nop
        move    {y('MUN')},a
        move    a,{y('MUG')}
        move    a,{y('MUG', True)}
; ---- the ColdFire's message ----------------------------------------------------
        move    #>${RB:x},r7
        move    x:>$205,r0
        nop
        nop
        move    x:(r0+$37),a
        and     #>$00ffff,a
        move    a1,x1
        move    x1,a
        and     #>$00c000,a
        move    #>$004000,x0
        cmp     x0,a
        bne     mk_dxQ
""" + chk() + """        move    x1,a
        and     #>$001000,a
        tst     a
        bne     mk_miscQ
mk_filtQ:
        move    x1,a
        and     #>$000100,a
""" + both("LCON")
    lo = [(0x3d, 1), (0x3d, 0), (0x3e, 1), (0x3e, 0), (0x3f, 1)]
    for i, n in enumerate(["KLC", "KLO", "GLO", "KHI", "GHI"]):
        h, hi = lo[i]
        body += f"        move    x:(r0+${h:x}),a\n"
        body += ("        and     #>$00ff00,a\n        asr     #$8,a,a\n" if hi else "        and     #>$0000ff,a\n")
        body += "        move    a1,x0\n"
        body += f"        move    x:(r0+${0x38 + i:x}),a\n        and     #>$00ffff,a\n        asl     #$8,a,a\n        add     x0,a\n"
        body += both(n)
    body += "        bra     mk_dxQ\nmk_miscQ:\n        move    x1,a\n        and     #>$000100,a\n" + both("DRV")
    body += ("        move    x1,a\n        and     #>$000e00,a\n        asr     #$9,a,a\n        neg     a\n"
             + both("GSH"))
    for h, n, sg in ((0x38, "GM", 0), (0x39, "IG", 0), (0x3a, "BIAS", 1), (0x3b, "SB", 1), (0x3c, "OG4", 0),
                     (0x3d, "CEIL", 0), (0x3e, "KNEE", 0), (0x3f, "Q4", 0)):
        body += f"        move    x:(r0+${h:x}),a\n        and     #>$00ffff,a\n"
        body += ("        asl     #$8,a,a\n        move    a1,a\n" if sg else "        asl     #$7,a,a\n")
        body += both(n)
    body += f"""        move    {y('CEIL')},a
""" + both("SAF") + f"""        move    {y('CEIL')},a
        move    {y('KNEE')},x0
        sub     x0,a
        asl     a
""" + both("W2")
    body += f"""mk_dxQ:
        move    {y('SV7')},a
        move    a,n1
        nop
        nop
        move    n1,r7
        move    x:>$206,r0              ; --- displaced ---
        rts

; ===========================================================================
; one sample (a) through the chain, r7 its channel's block; out in a
; ===========================================================================
mk_chQ:
        asr     #$2,a,a                 ; 12 dB of headroom
        move    a,{y('X')}
        move    {y('LCON')},b
        tst     b
        beq     mk_nlcQ
        move    {y('X')},b
""" + lp('KLC', 'S1H', 'S1L', 5) + f"""        move    b,{y('X')}              ; x - LP(x): the first high-pass
""" + lp('KLC', 'S2H', 'S2L', 5) + f"""        move    b,{y('X')}              ; the second
mk_nlcQ:
        move    {y('X')},b
""" + lp('KLO', 'SLH', 'SLL') + f"""        move    a,x1                    ; LP(x)
        move    {y('GLO')},x0
        mpy     x1,x0,a
        asl     #$2,a,a
        move    {y('X')},b
        add     b,a                     ; x + (A - 1) LP(x)
        move    a,{y('X')}
        move    {y('X')},b
""" + lp('KHI', 'SHH', 'SHL') + f"""        move    b,x1                    ; x - LP(x)
        move    {y('GHI')},x0
        mpy     x1,x0,a
        asl     #$2,a,a
        move    {y('X')},b
        add     b,a                     ; x + (A - 1) HP(x)
        move    {y('DRV')},b
        tst     b
        beq     mk_ndQ
        move    a,x0
        move    {y('GM')},x1
        mpy     x1,x0,a
        move    {y('GSH')},b
        normf   b1,a                    ; x 2^k
        move    {y('BIAS')},x0
        add     x0,a
        move    #>$7fffff,x0
        cmp     x0,a
        tgt     x0,a
        move    #>$800000,x0
        cmp     x0,a
        tlt     x0,a
        move    a,x0                    ; z
        mpy     x0,x0,a
        move    a,x1
        mpyi    #>$2aaaab,x1,a          ; z^2 / 3
        move    a,x1
        mpy     x1,x0,a                 ; z^3 / 3
        neg     a
        add     x0,a
        move    {y('SB')},x0
        sub     x0,a
        move    a,x0
        move    {y('IG')},x1
        mpy     x1,x0,a
        tfr     a,b                     ; the DC blocker: x - x' + R y'
        move    {y('DCY')},x0
        mpyi    #>${R_DC:x},x0,a
        add     b,a
        move    {y('DCX')},x0
        sub     x0,a
        move    b,{y('DCX')}
        move    a,{y('DCY')}
mk_ndQ:
        move    a,x0
        move    {y('OG4')},x1
        mpy     x1,x0,a
        asl     #$4,a,a                 ; full scale again
        move    {y('SAF')},b
        tst     b
        beq     mk_sxQ
        tfr     a,b
        abs     b
        move    {y('KNEE')},x0
        cmp     x0,b
        ble     mk_sxQ
        move    b,{y('CLIP')}
        sub     x0,b
        move    {y('W2')},x0
        cmp     x0,b
        bge     mk_ssatQ
        move    b,{y('TMP')}
        move    b,x0
        mpy     x0,x0,b
        move    b,x1
        move    {y('Q4')},x0
        mpy     x1,x0,b
        asl     #$2,b,b
        neg     b
        move    {y('TMP')},x0
        add     x0,b
        move    {y('KNEE')},x0
        add     x0,b
        bra     mk_ssgnQ
mk_ssatQ:
        move    {y('CEIL')},b
mk_ssgnQ:
        tst     a
        bge     mk_sposQ
        neg     b
mk_sposQ:
        tfr     b,a     a,y0            ; (the parallel move: a stock form; y0 is free)
mk_sxQ:
        rts

; ===========================================================================
; the first frame (or Y as the boot left it): both blocks cleared (flat, 0 dB, SAFETY off until the
; ColdFire's first message), the filters' k as the ColdFire will send them
; ===========================================================================
mk_initQ:
        move    {y('SV7')},x1           ; saved already: kept
        clr     b
        move    #>${LB:x},r0
        nop
        nop
        do      #<$80,>mk_i1Q
        move    b,y:(r0)+
mk_i1Q:
        nop
        move    #>$200000,a             ; OUT 0 dB
""" + both("OG4") + f"""        move    #>${f24(kof(100.0)):x},a
""" + both("KLO") + f"""        move    #>${f24(kof(8000.0)):x},a
""" + both("KHI") + f"""        move    #>${MAGIC:x},a
        move    a1,{y('MAGIC')}
        move    x1,{y('SV7')}
        rts

; ===========================================================================
; The light to the ColdFire (A P:$2ee, `move x:>$203,r1`, after the MAIN pack): three bytes in the
; low byte of the low word of MAIN's longs 23..25 in the read-back about to go (x:$206 + $100 + 2i +
; 1; the pack left that byte zero): $a5, SAFETY's light (bit 0 L, bit 1 R), the sum of the two mod
; 256. The ColdFire clears them again. Free here: the data ALU, r1, n1; r0 (reloaded as stock left
; it); r7 rides in n1.
; ===========================================================================
mk_pubQ:
; MASHUP: MAIN's pack again, from the live samples kept in the block (mk_mainQ), over stock's
        move    x:>$206,a
        add     #>$000100,a
        move    a,r0
        move    x:>$207,a
        add     #>$000321,a
        move    a,r1
        move    #$1,n1
        nop
        nop
        jsr     $55a
        move    r7,a
        move    a,n1
        move    #>${RB:x},r7
        move    x:>$206,a
        add     #>$00012e,a             ; + $100, + long 23
        move    a,r0
        move    #>$0000a5,x0
        bsr     mk_pbyQ
        clr     b
        move    {y('CLIP', True)},a
        tst     a
        beq     mk_pl1Q
        move    #>$000001,b
mk_pl1Q:
        move    {y('CLIP')},a
        tst     a
        beq     mk_pl2Q
        move    #>$000002,x0
        add     x0,b
mk_pl2Q:
        clr     a
        move    a,{y('CLIP', True)}
        move    a,{y('CLIP')}
        move    b,x0
        bsr     mk_pbyQ
        move    #>$0000a5,a
        add     x0,a
        and     #>$0000ff,a
        move    a1,x0
        bsr     mk_pbyQ
        move    n1,r7
        move    x:>$205,r0              ; r0 as P:$2ec left it
        move    x:>$203,r1              ; --- displaced ---
        rts
; x0 into the low byte of the long at r0's low word; r0 to the next long
mk_pbyQ:
        move    x:(r0+1),a
        and     #>$ffff00,a
        add     x0,a
        move    a,x:(r0+1)
        lua     (r0+2),r0
        rts
"""
    return body

# ---- the ColdFire's tables ---------------------------------------------------------------------
def tables():
    L = ["/* Generated by gen.py. */", "#include <stdint.h>"]
    def arr(t, name, rows):
        L.append(f"static const {t} {name} = {{")
        for r in rows:
            L.append("    " + (("{" + ", ".join(str(x) for x in r) + "},") if isinstance(r, list) else f"{r},"))
        L.append("};")
    arr("uint32_t", "mk_klc[128]", [filt_words(v, 64, 64)[0] for v in range(128)])
    arr("uint32_t", "mk_glo[128]", [filt_words(0, v, 64)[2] for v in range(128)])
    arr("uint32_t", "mk_ghi[128]", [filt_words(0, 64, v)[4] for v in range(128)])
    L.append(f"#define MK_KLO {filt_words(0, 64, 64)[1]}u\n#define MK_KHI {filt_words(0, 64, 64)[3]}u")
    for s_, nm in ((0, "mk_lc"), (1, "mk_lo"), (2, "mk_hi")):
        arr("int8_t", f"{nm}_crv[128][{NPT}]", [curve(s_, v) for v in range(128)])
    arr("int16_t", "mk_cos[120]", [int(round(256 * math.cos(math.radians(3 * i)))) for i in range(120)])   # 3 degrees a step
    dr = [drive_params(v) if v else (0.5, 0, 0, 0, 0) for v in range(128)]
    arr("uint16_t", "mk_dr[128][5]", [[u16(min(g, 0.99998)), k, u16(min(ig, 0.99998)), s16(b), s16(sb)] for g, k, ig, b, sb in dr])
    arr("uint16_t", "mk_og4[128]", [u16(min(10 ** (db_of(v) / 20) / 4, 0.99998)) for v in range(128)])
    sf = [safety_params(v) if v else (0.99997, 0.7, 0.3) for v in range(128)]
    arr("uint16_t", "mk_sf[128][3]", [[u16(c), u16(k), u16(min(q, 0.99998))] for c, k, q in sf])
    arr("uint16_t", "mk_lc_hz[128]", [int(round(lc_hz(v))) for v in range(128)])
    return "\n".join(L) + "\n"

if __name__ == "__main__":
    (HERE / "mocktron.asm").write_text(asm())
    (HERE / "mk_tables.h").write_text(tables())
    print("wrote mocktron.asm, mk_tables.h")
