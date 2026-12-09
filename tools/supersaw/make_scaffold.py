"""SAWWW's ColdFire unit from WAVE CF's scaffold (4 Dec 2026; code written by Claude).

modules/wavecf/wavecf.s before its generated engine is the machine scaffold Sam Banks copied from modules/octa303
(the list row, SRC SETUP, the signature, the Part validator, the page clone, the render call).  This writes
modules/sawww/sawww.s from it once: prefix sw_, signature 'S','W',1, SAWWW's page, and in place of the engine a
record for the DSP (tools/supersaw/gen_ssaw.py) at the frame's last call.  sawww.s is then edited by hand; run
this again only to start over from a newer scaffold.
usage (repo root): python3 tools/supersaw/make_scaffold.py"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_ssaw as G

src = open('modules/wavecf/wavecf.s').read()
s = src[:src.index('| >>> GENERATED ENGINE')]
s = re.sub(r'\bwc_', 'sw_', s); s = s.replace('WC_', 'SW_')

def cut(a, b, new=''):
    global s
    i = s.index(a); j = s.index(b, i)
    s = s[:i] + new + s[j:]

# ---- the header
cut('| ====', '        .text', '''| ============================================================================
| SAWWW (ColdFire) -- a super saw machine on a FLEX track (GNU as; DRAM unit: -mcpu=54455)
|
| A row of the track's machine list ("SAWWW", signature 'S','W',1 in the Part like OCTA-303's 'T','B',1).
| The voice is on the DSP, at the per-track source seam (tools/supersaw/gen_ssaw.py, the tail of OCTA303
| SEAM's o3h.asm): this unit only tells it the knobs.  PLAYBACK: TUNE DETN MIX CHRD HPF.  The track's AMP
| page, its FX and its LFOs act on it as on any track.
|
| The scaffold (the machine list, SRC SETUP, the Part validator, the page clone, the render call) is
| modules/wavecf's, which is modules/octa303's, copied (tools/supersaw/make_scaffold.py): see octa303.s
| for the sites and their contracts.  What is SAWWW's: the signature, the page, and in sw_render a record
| for the DSP at the frame's last call, where WAVE writes its engine's samples.
|
| One limit for every machine: MC_LIMIT of them in a Part (modules/hooks, mc_sig_table).
| ============================================================================

''')
s = s.replace("        .global eng_init, eng_adsr, eng_pos, eng_on, eng_off, eng_setup, eng_render, wcf_note, wcf_init, wcf_knobs, wcf_scale, wcf_setup, wcf_amp, wcf_clock, wcf_kill\n", '')
s = s.replace("        .global wcf_table\n", '')
s = s.replace("        .set    S_STARTF,40", "        .set    S_DEAD,40                       | STOP has ended the note: latched, silent, until the next START\n        .set    S_STARTF,40")
s = s.replace("        .set    S_INIT,36                       | the engine has been initialised", "        .set    S_INIT,36                       | the track's first record has gone (it clears the DSP's high-pass state)")
# ---- the render call
old = "        bsr     sw_start                | the engine, the knobs and the note\n"
assert old in s; s = s.replace(old, '')
old = "        clr.l   S_LATCHED(%a3)          | not ours: stock from here on\n"
assert old in s; s = s.replace(old, old + "        clr.l   S_INIT(%a3)\n")
old = "        bsr     sw_knobs                | this call's knobs, before the record is neutralised\n        bsr     sw_amp                  | and the DSP's AMP attack, never instant\n"
assert old in s; s = s.replace(old, '')
# STOP and a signature that has gone: WAVE's engine ended its voices in sw_amp; here the track goes dead
# (latched still, so the slot's sample, if it has one, never plays with SAWWW's knobs as its own) or back to stock
old = "        moveq   #1,%d0\n        move.l  %d0,S_LATCHED(%a3)\n"
assert s.count(old) == 1; s = s.replace(old, old + "        clr.l   S_DEAD(%a3)\n        move.l  TRANSPORT,%d0           | the transport as this note starts (the STOP test below)\n        move.l  %d0,S_RUN(%a3)\n")
old = "        clr.l   4(%a0)                  | the retrig count the packer latched: no stock retrigs\n        bra     .Lison\n"
assert s.count(old) == 1; s = s.replace(old, old.replace("bra     .Lison", "bra     .Lslive                 | (not through the STOP test: stock may clear the kill bit after this frame)"))
old = "        clr.l   S_INIT(%a3)\n.Lison:\n        tst.l   S_LATCHED(%a3)\n        beq     .Lstock\n"
assert s.count(old) == 1; s = s.replace(old, """        clr.l   S_INIT(%a3)
        clr.l   S_DEAD(%a3)
.Lison:
        tst.l   S_LATCHED(%a3)
        beq     .Lstock
        move.l  %d2,%d0                 | still SAWWW's?  A Part, a pattern's Part, a project or the machine list can
        bsr     sw_sigcur               | take the signature away without a trig: stock's then (clobbers d1, a0)
        beq     .Lnot
        tst.l   S_DEAD(%a3)
        bne     .Lslive
        move.l  TRANSPORT,%d0           | STOP ends the note (the voice has no end of its own: the DSP plays for as
        move.l  S_RUN(%a3),%d1          | long as its record comes): the transport's running -> stopped edge,
        move.l  %d0,S_RUN(%a3)
        subq.l  #1,%d1
        bne     .Lsrun                  | it was not running
        subq.l  #1,%d0
        bne     .Lskill                 | it was, and is not now
.Lsrun:
        moveq   #0,%d0                  | or STOP STOP: stock's kill mask, the bit stock's kill pass tests for its
        move.b  KILLMASK,%d0            | own voices (a note played while stopped; a trig of the track clears it)
        btst    %d2,%d0
        beq     .Lslive
.Lskill:
        moveq   #1,%d0                  | dead until the track's next START: the stock call stays neutral and
        move.l  %d0,S_DEAD(%a3)         | pinned, no record goes, and what the call ships is silenced (.Lrender)
        clr.l   S_INIT(%a3)
.Lslive:
""")
old = "        bsr     sw_knobs                | a first call [0,n): the record is untouched\n"
assert old in s; s = s.replace(old, '')
cut('.Lrender:\n', '.Ldone:\n', '''.Lrender:
        tst.l   S_DEAD(%a3)
        beq     .Lrlive
        moveq   #0,%d0                  | a dead track: silence over what this call shipped (the slot's sample, if
        move.b  3(%a2),%d0              | it has one, at rate 1.0), and no record
        beq     .Ldone
        lea     16(%a2),%a0
.Lrzero:
        clr.l   (%a0)+
        clr.l   (%a0)+
        subq.l  #1,%d0
        bne     .Lrzero
        bra     .Ldone
.Lrlive:
        moveq   #16,%d0
        cmp.l   64(%sp),%d0             | the frame's last call: the record for the DSP, over the header the
        bne     .Ldone                  | stock call wrote (as OCTA303 SEAM's: the packer's slot of the track)
        move.l  52(%sp),%d0             | 0x80001c90 + (ping & 1) * 0xa80 + 336 * track
        move.l  #336,%d1
        muls.l  %d1,%d0
        add.l   #0x80001c90,%d0
        moveq   #1,%d1
        and.l   56(%sp),%d1
        beq     .Lrc0
        add.l   #0xa80,%d0
.Lrc0:
        move.l  %d0,%a0
        move.l  #SW_SIG0,%d0
        move.w  %d0,(%a0)+              | w0 the signature
        moveq   #1,%d0                  | w1 bit 0: the track's first record clears the high-pass state
        tst.l   S_INIT(%a3)
        beq     .Lrc1
        moveq   #0,%d0
.Lrc1:
        move.w  %d0,(%a0)+
        move.l  #SW_SIG1,%d0
        move.w  %d0,(%a0)+              | w2 the signature
        moveq   #0,%d0
        move.w  (%a4),%d0               | w3 TUNE: the note (C3 = 48) << 8 with the fraction
        bsr     sw_pword
        add.l   #48*256,%d0
        bpl     .Lrc2
        moveq   #0,%d0
.Lrc2:
        move.l  #0x7fff,%d1
        cmp.l   %d1,%d0
        ble     .Lrc3
        move.l  %d1,%d0
.Lrc3:
        move.w  %d0,(%a0)+
        move.w  2(%a4),%d0              | w4 DETN, w5 MIX, w6 CHRD, w7 HPF: the page's words (raw << 8)
        move.w  %d0,(%a0)+
        move.w  4(%a4),%d0
        move.w  %d0,(%a0)+
        move.w  6(%a4),%d0
        move.w  %d0,(%a0)+
        move.w  8(%a4),%d0
        move.w  %d0,(%a0)+
        moveq   #1,%d0
        move.l  %d0,S_INIT(%a3)
''')
cut('| ---- sw_start:', '| ---- sw_voice:')
cut('| ---- sw_amp:', '| ---- sw_pword:')
s = s.replace("        .set    SW_DLEN,        0x194 ", "        .set    SW_SIG0,        0x%04x          | the record's signature (gen_ssaw.SIG0, SIG1)\n        .set    SW_SIG1,        0x%04x\n        .set    SW_DLEN,        0x194 " % (G.SIG0, G.SIG1))
assert 'SW_SIG0,' in s
# ---- the signature: 'S', 'W', 1
for a, b in (("cmp.l   #0x57,%d1               | 'W'", "cmp.l   #0x53,%d1               | 'S'"),
             ("cmp.l   #0x56,%d1               | 'V'", "cmp.l   #0x57,%d1               | 'W'")):
    assert a in s; s = s.replace(a, b)
n57 = len(re.findall(r'#0x57,%d2', s)); n56 = len(re.findall(r'#0x56,%d2', s)); assert (n57, n56) == (2, 2), (n57, n56)
s = s.replace('#0x57,%d2', '#0x53,%d2').replace('#0x56,%d2', '#0x57,%d2')
# ---- the page's data
def name6(t): return '        .ascii  "%s"\n        .byte   %s\n' % (t, ', '.join('0' * 1 for _ in range(6 - len(t))))
names = ('TUNE', 'DETN', 'MIX', 'CHRD', 'HPF', '----')
cut('sw_scnt:', '        .align  4\n| ---- sw_fmt_chrd', '''sw_scnt:                                | SETUP: six unused knobs (not drawn: sw_mflags)
        .long   128, 128, 128, 128, 128, 128
sw_sfmts:
        .long   FMT_PLAIN, FMT_PLAIN, FMT_PLAIN, FMT_PLAIN, FMT_PLAIN, FMT_PLAIN
sw_mflags:
        .long   0x00000000, 0x00011111          | P+0x18a (p8-p11), P+0x18e (p0-p7), a nibble each, low first: the five
                                                | knobs drawn and staged, the sixth and SETUP's six not (PARAM_PAGES.md 3b: a zero
                                                | nibble is neither, as THRU's unused slots); no link brackets (FLEX's STRT/LEN, RTRG/RTIM)
sw_snames:
''' + ''.join(name6('----') for _ in range(6)) + '''sw_mins:
        .long   64 + TUNE_LO, 0, 0, 0, 0, 0
sw_cnts:                                | TUNE DETN MIX CHRD HPF ----
        .long   TUNE_HI - TUNE_LO + 1, 128, 128, %d, 128, 128
sw_zero6:
        .long   0, 0, 0, 0, 0, 0
sw_fmts:
        .long   sw_fmt_tune, FMT_PLAIN, FMT_PLAIN, sw_fmt_chrd, FMT_PLAIN, FMT_PLAIN
sw_title:
        .ascii  "SAWWW"
        .byte   0, 0, 0, 0
sw_names:
''' % G.NCH + ''.join(name6(t) for t in names) + '''sw_defaults:                            | DETN MIX CHRD HPF ----: a classic super saw, one note, the high-pass on it
        .byte   50, 100, 0, 64, 0
sw_mdefs:                               | a new SAWWW track: PLAYBACK (TUNE 64 = C3), SETUP
        .byte   64, 50, 100, 0, 64, 0
        .byte   0, 0, 0, 0, 0, 0

''')
old = "        moveq   #31,%d1\n        cmp.l   %d1,%d0\n        bls     .Lfc_o\n"
assert old in s; s = s.replace(old, old.replace('#31', '#%d' % (G.NCH - 1)))
cut('sw_chords:', '| ---- runtime state', 'sw_chords:                              | gen_ssaw.CHORDS, eight bytes each\n'
    + ''.join('        .ascii  "%s"\n        .fill   %d, 1, 0\n' % (c[0], 8 - len(c[0])) for c in G.CHORDS) + '\n')
cut('sw_fmt_oct:', 'sw_fmt_lbl:')                    # SETUP's two label formatters: SAWWW's SETUP is plain
s = s.replace('wavecf.s', 'wavecf.s').replace('WAVE track', 'SAWWW track').replace("WAVE's", "SAWWW's")
code = '\n'.join(l.split('|')[0] for l in s.splitlines())
for bad in ('wcf_', 'eng_', 'S_ENG(', 'sw_start', 'sw_knobs', 'sw_amp'):
    assert bad not in code, (bad, [l for l in code.splitlines() if bad in l][:3])
# LFO SETUP's destination names (octa303.s o3_lfo_name, the same site and contract; HOOKS chains it)
old = "| ---- the hooks (ANALOG BD's, the same sites and contracts)"
assert s.count(old) == 1
s = s.replace(old, """| sw_lfo_name -- Detour 0x4003bff0 (`mvs.b (a0),d0; lea 0x400d5f38,a0`, 8 bytes) in the LFO PMTR
| formatter 0x4003bf64 (octa303.s o3_lfo_name, copied): for a PLAYBACK destination the formatter takes the
| track's machine (a0 = Part + 0x8eda2 + track, d1 = the track) and indexes PB_TABLE, so a SAWWW track
| (stored FLEX) drew FLEX's PTCH STRT LEN RATE RTRG RTIM.  On a signed track the machine's record goes
| to a2 (TUNE DETN MIX CHRD HPF) and the formatter resumes after its own lookup, 0x4003c058; every other
| track: the next machine's routine when there is one, else the displaced lea and 0x4003c054.  The
| formatter keeps d1, d2 and a4 across here; scratch d0, d3, a0, a1 (as o3_lfo_name uses them).
        .global sw_lfo_name
sw_lfo_name:
        move.l  %a0,-(%sp)              | entry a0 (machine byte) for the next machine
        mvs.b   (%a0),%d0               | displaced: the machine
        moveq   #1,%d3
        cmp.l   %d3,%d0                 | FLEX
        bne     .Lsl_other
        move.l  %d1,-(%sp)
        suba.l  %d1,%a0
        suba.l  #0x22,%a0               | Part' (Part + 0x8ed80)
        move.l  %d1,%d0
        bsr     sw_sig                  | (clobbers d1)
        beq     .Lsl_flex
        bsr     sw_mdesc                | d0 = the machine's record (keeps d2, a2, a3)
        move.l  (%sp)+,%d1
        addq.l  #4,%sp                  | drop entry a0
        movea.l %d0,%a2
        jmp     0x4003c058
.Lsl_flex:
        move.l  (%sp)+,%d1
.Lsl_other:
        move.l  (%sp)+,%a0              | restore entry a0
        .if     HK_MACHINE_ROWS
        .if     MC_HAS_LFO_NAME
        jmp     MC_NEXT_LFO_NAME
        .endif
        .endif
        mvs.b   (%a0),%d0               | machine again (sw_sig clobbered d0 on a FLEX miss)
        lea     PB_TABLE,%a0            | displaced
        jmp     0x4003c054

""" + old)
open('modules/sawww/sawww.s', 'w').write(s)
print('wrote modules/sawww/sawww.s', len(s.splitlines()), 'lines')
