#!/usr/bin/env python3
"""MASHBUS under the port: the master bus on core 0 and its ColdFire half.

    OT_PROJECT=<dir> python3 tools/verify/verify_mashbus.py REMIX

The fixture is stems_fixture.build8 on OT_PROJECT: eight FLEX tracks, each its own sound, a trig on step
1, tracks 2 and 4 at other levels. `audio start tracks` gives each sample's ESAI words (MAIN after the bus,
the cue pair) and the eight stems tapped at P:$2d5 (before it). The bus runs one frame late, so MAIN at
sample i is the bus of sample i - 16.

  generated  modules/mashbus/gen.py --check: mashbus.asm is what the template and MOCKTRON's code make
  idle       MAIN against the sum of the stems (each stem truncated on its own: within 8); the tracks'
             MAIN gains differ (STEM REC's mirror)
  cue        the cue pair is the MAIN pair times one factor at every place of the frame, the bus idle and
             MOCKTRON's GAIN down: the cue mix after msb_main is never late
  mash       MASHUP's block held through the gate's seam (msb_test): the chosen tracks replaced by M,
             the others exact; no tracks; half a share
  filters    their words held through the seam, tracks 2-8 chosen, h 1: LP DOWN and HP BUILD against a
             model of their filters; the cost of both with MASHUP on core 0 (LOAD METER's busy over the frame)
  config     ACCEL, DECEL, 1/32, 1/8 triplet, SCRAMBLE 1/8 + 1/16, SCRAMBLE MIX + 1/16: what MASHUP plays
  fxkeys     LP DOWN (trig 1) held: the filters' share at 1, its flag, its sweep running; HP BUILD added: both
             flags, the sweep going on; both let go: all back to 0
  keys       FUNC + DOWN to MASHUP, track 1 chosen, 1/8 held just after its kick: the kick again every
             11,024 samples (1/8 at 120 BPM, as Robbie's), the first a frame after the stem's
  mocktron   [MIX] twice, GAIN (knob E) 33 clicks down: MAIN a frame late is the stems' sum at -6.2 dB
             (MOCKTRON's chain on the bus, its message from the frame builder); GAIN back to 0 dB
  page       NO in the MIXER closes it and opens nothing; [MIX] twice: MOCKTRON's window; YES: the tracks
             window; TRACK 2 and 5 out; YES: MOCKTRON's again; NO: closed; [MIX] closes MOCKTRON; the
             battery RAM holds the tracks
SKIPs without the port, the module or OT_PROJECT.
"""
from __future__ import annotations

import math
import os
import pathlib
import shutil
import struct
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools")); import toolpath  # noqa: E402,F401
sys.path.insert(0, str(ROOT / "tools/emu"))
sys.path.insert(0, str(ROOT / "tools/verify"))
EMU = ROOT / "out/emu/ot_emu"
IMAGE = ROOT / "out/mainos_bus.bin"
ELF = ROOT / "out/platform/runtime/runtime.elf"
OUT = ROOT / "out/mashbus_verify"
TMODE = 0x460D16F0                      # the trig mode: 5 = DELAY CONTROL, MASHUP's
NV_TRK = 0x100F8600                     # the tracks ('T', mask, sum)
KEYS = {"no": (0x26, 2), "yes": (0x26, 1), "mixer": (0x26, 0), "play": (0x25, 0), "func": (0x25, 5),
        "down": (0x24, 0), **{f"t{k + 1}": (0x22, k) for k in range(8)},
        **{f"trig{k + 1}": (0x20 + k // 8, k % 8) for k in range(16)}}
# msb_s (mashbus.c): mask @0, ready @4, win @8; mk_s (mocktron_page.c): v[6] @0, win @108
S_MASK, S_WIN = 0, 8
MK_V, MK_WIN = 0, 108
LAG = 16                                # the bus: one frame late
FAILS = []


def check(label, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        FAILS.append(label)


def symbols():
    nm = shutil.which("m68k-elf-nm") or shutil.which("m68k-linux-gnu-nm")
    out = subprocess.run([nm, str(ELF)], capture_output=True, text=True).stdout
    return {f[2]: int(f[0], 16) for f in (l.split() for l in out.splitlines()) if len(f) == 3}


class Port:
    """One `ot_emu --interactive` child, one line out and one line back."""

    def __init__(self, argv, log):
        self.log = open(log, "w")
        self.p = subprocess.Popen([str(EMU), *map(str, argv)], cwd=ROOT, stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        self.held = {}
        self.reply("ready")

    def reply(self, head):
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("the port exited")
            w = line.split()
            if w and w[0] in (head, "err"):
                if w[0] == "err":
                    raise RuntimeError(line.strip())
                return line.strip()
            self.log.write(line)

    def cmd(self, c, head="ok"):
        self.p.stdin.write(c + "\n")
        self.p.stdin.flush()
        return self.reply(head)

    def run(self, ms):
        self.cmd(f"run {ms}")

    def peek(self, a, n):
        return bytes.fromhex(self.cmd(f"peek {a:#x} {n}", "peek").split()[1])

    def long(self, a):
        return struct.unpack(">i", self.peek(a, 4))[0]

    def poke(self, a, data):
        self.cmd(f"poke {a:#x} {bytes(data).hex()}")

    def key(self, name, down, ms=150):
        row, bit = KEYS[name]
        m = self.held.get(row, 0)
        self.held[row] = m | (1 << bit) if down else m & ~(1 << bit)
        self.cmd(f"key {row:#x} {self.held[row]:#x}")
        self.run(ms)

    def tap(self, name, ms=300):
        self.key(name, True, 100)
        self.key(name, False, ms)

    def knob(self, k, delta, ms=300):
        self.cmd(f"knob {0x30 + k:#x} {delta}")
        self.run(ms)

    def frames(self, words):
        import array
        line = self.cmd("audio read", "audio").split()
        n = int(line[1])
        a = array.array("h")
        if n:
            a.frombytes(bytes.fromhex(line[2]))
        return [tuple(a[i * words:(i + 1) * words]) for i in range(n)]

    def quit(self):
        try:
            self.cmd("quit")
        except Exception:
            self.p.kill()
        self.log.close()


def boot(fx, tag, lcd=None):
    argv = ["--image", IMAGE, "--interactive", "--card", fx["card"], "--mount", "--set", fx["set"],
            "--project", fx["project"], "--internal-clock", "--rtc", "0", "--dsp"]
    if lcd:
        argv += ["--lcd", lcd]
    p = Port(argv, OUT / f"port_{tag}.txt")
    p.cmd("frame on")
    p.run(1500)
    return p


def stems(f):
    return [f[8 + 2 * k] for k in range(8)], [f[9 + 2 * k] for k in range(8)]


def worst(fr, ref):
    """the largest |MAIN - ref(the sample a frame before)| over L and R (the bus runs a frame late)"""
    d = 0
    for i in range(LAG, len(fr)):
        sl, sr = stems(fr[i - LAG])
        rl, rr = ref(sl, sr, fr[i - LAG])
        d = max(d, abs(fr[i][2] - rl), abs(fr[i][3] - rr))
    return d


def framing(fr):
    """the port builds each sample's ESAI record from ring words by a rule whose phase can differ by host
    (the -9 rule, tools/emu/ot_emu/dsp.cpp): on some hosts the words after MAIN L come from the next
    sample, without this module too. Measured on an idle capture: the sample offset, in -1..1, of MAIN R
    (word 3, against the stems' R) and of the cue (words 4/5, against MAIN) relative to MAIN L (word 2,
    which the stems are paired with). A whole-sample offset, the same for the whole capture, is all it
    absorbs: a cue or MAIN late at some places of the frame still fails."""
    def resid(w, o, ref):
        idx = range(LAG + 2, len(fr) - 2)
        r = [ref(i) for i in idx]
        v = [fr[i + o][w] for i in idx]
        den = sum(a * a for a in r) or 1
        k = sum(a * b for a, b in zip(r, v)) / den
        return max(abs(b - k * a) for a, b in zip(r, v)), k
    offs = {}
    offs[3] = min((-1, 0, 1), key=lambda o: resid(3, o, lambda i: sum(stems(fr[i - LAG])[1]))[0])
    offs[4] = min((-1, 0, 1), key=lambda o: resid(4, o, lambda i: fr[i][2])[0])
    offs[5] = min((-1, 0, 1), key=lambda o: resid(5, o, lambda i: fr[i + offs[3]][3])[0])
    return offs


def align(fr, offs):
    """each record with words 3-5 taken from the record their offset names (framing)"""
    out = []
    for i in range(1, len(fr) - 1):
        f = list(fr[i])
        for w, o in offs.items():
            f[w] = fr[i + o][w]
        out.append(tuple(f))
    return out


def part_live(p, sym, fx_sounding):
    T, S = sym["msb_test"], sym["msb_s"]

    def scen(on, g, l, r, stages, mask, ms=1500):
        """one capture with every stem sounding: a capture under the port can come back silent on
        every stem, with or without this module, so a silent one is taken again (up to four
        times) rather than compared"""
        p.poke(T, struct.pack(">iiiii", on, g, l, r, stages))
        p.poke(S + S_MASK, struct.pack(">i", mask))
        p.run(300)
        for _ in range(4):
            p.cmd("audio start tracks")
            p.run(ms)
            fr = p.frames(24)
            peaks = [max(abs(f[8 + 2 * k]) for f in fr) for k in range(8)] if fr else [0]
            if all(peaks) and max(peaks) > 1000:
                return align(fr, offs) if offs else fr
        check("live: a capture with every stem sounding", False)
        return fr

    for key, delta in (("t2", -40), ("t4", -20)):           # tracks 2 and 4: other MAIN gains, set
        p.tap(key)                                          # through the panel, which recomputes them
        p.knob(6, delta, 400)                               # (encoder 6 is LEVEL)
    p.tap("t1")
    p.run(300)
    gs = p.peek(sym["stems_gstate"] + p.long(sym["stems_gsel"]), 96)
    gains = [struct.unpack(">i", gs[12 * k + 8:12 * k + 12])[0] for k in range(8)]
    check(f"idle: the tracks' MAIN gains differ ({[hex(g) for g in gains]})",
          gains[1] < gains[0] and gains[3] < gains[0] and gains[1] != gains[3])
    offs = {}
    fr = scen(0, 0, 0, 0, -1, 0xFF)
    offs.update(framing(fr))
    print(f"  [info] the port's ESAI records: MAIN R, cue L, cue R at {offs[3]:+d}, {offs[4]:+d}, {offs[5]:+d} "
          f"samples against MAIN L (0 on most hosts)")
    fr = align(fr, offs)
    peaks = [max(abs(f[8 + 2 * k]) for f in fr) for k in range(8)]
    check(f"idle: every stem sounds (peaks {peaks})", all(peaks) and fx_sounding)
    d = worst(fr, lambda sl, sr, f: (sum(sl), sum(sr)))
    check(f"idle: MAIN a frame late is the sum of the stems (worst {d})", d <= 8)
    cue(fr, "idle")
    fr = scen(1, 0x7FFF, 0, 0, -1, 0xFE)
    d = worst(fr, lambda sl, sr, f: (sl[0], sr[0]))
    check(f"mash: tracks 2-8 chosen, g 1, M 0 -> track 1 alone (worst {d})", d <= 1)
    fr = scen(1, 0x7FFF, 0, 0, -1, 0x01)
    d = worst(fr, lambda sl, sr, f: (sum(sl) - sl[0], sum(sr) - sr[0]))
    check(f"mash: track 1 chosen, g 1, M 0 -> the other seven (worst {d})", d <= 8)
    fr = scen(1, 0x7FFF, 1000, -700, -1, 0xFF)
    d = worst(fr, lambda sl, sr, f: (1000, -700))
    check(f"mash: every track chosen, g 1, M (1000, -700) -> M (worst {d})", d <= 1)
    fr = scen(1, 0x7FFF, 0, 0, -1, 0x00)
    d = worst(fr, lambda sl, sr, f: (sum(sl), sum(sr)))
    check(f"mash: no track chosen -> MAIN as it was (worst {d})", d <= 8)
    fr = scen(1, 0x4000, 0, 0, -1, 0xFE)
    d = worst(fr, lambda sl, sr, f: (sl[0] + (sum(sl) - sl[0]) // 2, sr[0] + (sum(sr) - sr[0]) // 2))
    check(f"mash: tracks 2-8 chosen, g 1/2 -> track 1 and half the rest (worst {d})", d <= 8)
    p.poke(T, struct.pack(">iiiii", 0, 0, 0, 0, -1))
    return scen


SIX = struct.Struct(">9i")             # msb_test from h on (mashbus.c's struct msbt)


def six(p, sym, h=0, flags=0, lp=(0, 0, 0), hp=(0, 0, 0, 0)):
    p.poke(sym["msb_test"] + 20, SIX.pack(h, flags, lp[0], hp[0], lp[1], lp[2], hp[1], hp[2], hp[3]))


def svf_coefs(fc, q):
    """LP DOWN's and HP BUILD's a1, a2, a3 and -k/2 as mashbus.c's tables hold them (Q15)"""
    g = math.tan(math.pi * fc / 44100)
    k = 1 / q
    a1 = 1 / (1 + g * (g + k))
    q15 = lambda v: min(32767, round(v * 32768))
    return q15(a1), q15(g * a1), q15(g * g * a1), (-round(k / 2 * 32768)) & 0xFFFF


def svf(x, c, hp):
    """the 2-pole state variable filter of fx.tmpl.asm with the Q15 coefficients c"""
    a1, a2, a3 = (v / 32768 for v in c[:3])
    k = -2 * ((c[3] ^ 0x8000) - 0x8000) / 32768
    ic1 = ic2 = 0.0
    y = []
    for v0 in x:
        v3 = v0 - ic2
        v1 = a1 * ic1 + a2 * v3
        v2 = ic2 + a2 * ic1 + a3 * v3
        ic1, ic2 = 2 * v1 - ic1, 2 * v2 - ic2
        y.append(v0 - k * v1 - v2 if hp else v2)
    return y


def part_six(p, sym, scen):
    """tracks 2-8 chosen, g 0, h 1: MAIN = track 1 + F(the other seven)"""
    rest = lambda f: (sum(stems(f)[0]) - stems(f)[0][0], sum(stems(f)[1]) - stems(f)[1][0])

    def model(fr, fn, skip):
        """the worst |MAIN - (track 1 + fn(the rest))| past skip samples, each side"""
        xl = [rest(fr[i - LAG])[0] for i in range(LAG, len(fr))]
        xr = [rest(fr[i - LAG])[1] for i in range(LAG, len(fr))]
        yl, yr = fn(xl), fn(xr)
        d = 0
        for j, i in enumerate(range(LAG, len(fr))):
            if j < skip:
                continue
            sl, sr = stems(fr[i - LAG])
            d = max(d, abs(fr[i][2] - sl[0] - yl[j]), abs(fr[i][3] - sr[0] - yr[j]))
        return round(d)

    c = svf_coefs(2000, 1.6)
    six(p, sym, h=0x7FFF, flags=0x01, lp=c[:3])
    fr = scen(1, 0, 0, 0, -1, 0xFE)
    d = model(fr, lambda x: svf(x, c[:3] + (0,), False), 600)
    check(f"filters: LP DOWN at 2 kHz, Q 1.6 -> track 1 + the state variable low pass of the rest (worst {d})", d <= 10)
    c = svf_coefs(500, 1.6)
    six(p, sym, h=0x7FFF, flags=0x02, hp=c)
    fr = scen(1, 0, 0, 0, -1, 0xFE)
    d = model(fr, lambda x: svf(x, c, True), 600)
    check(f"filters: HP BUILD at 500 Hz, Q 1.6 -> track 1 + the state variable high pass of the rest (worst {d})",
          d <= 10)
    if "lm_dsp" not in sym:
        print("  [info] no LOAD METER in this remix: the cost is not measured")
        six(p, sym)
        p.poke(sym["msb_test"], struct.pack(">iiiii", 0, 0, 0, 0, -1))
        return
    L = sym["lm_dsp"]
    busy = lambda: struct.unpack(">ii", p.peek(L + 8, 8))
    six(p, sym)
    scen(0, 0, 0, 0, -1, 0xFE, ms=600)
    b0, p0 = busy()
    six(p, sym, h=0x7FFF, flags=0x03, lp=svf_coefs(2000, 1.6)[:3], hp=svf_coefs(500, 1.6))
    scen(1, 0x7FFF, 1000, -700, -1, 0xFE, ms=600)
    b1, p1 = busy()
    print(f"  [info] core 0 busy: idle {b0}/{p0}, MASHUP and both filters {b1}/{p1}: "
          f"+{round((b1 - b0) * 2 / 16)} cycles a sample")
    check(f"filters: core 0 with MASHUP and both filters within its frame ({b1}/{p1} = {b1 / max(p1, 1):.2f})",
          0 < b1 < 0.95 * p1)
    six(p, sym)
    p.poke(sym["msb_test"], struct.pack(">iiiii", 0, 0, 0, 0, -1))


def part_config(p, sym):
    """Robbie's keys back in their places: what each held key makes MASHUP play (mu_s.applied; mashbus.c's start)"""
    want = {"trig5": (1, 1, 1), "trig6": (1, 1, 2), "trig13": (1, 4, 0), "trig14": (1, 5, 0)}   # kind, length, ACCEL
    for key, w in want.items():
        p.key(key, True, 500)
        c = p.long(sym["mu_s"] + 40)
        p.key(key, False, 400)
        got = (c & 15, c >> 4 & 15, c >> 10 & 3)
        check(f"config: {key} held -> kind, length, ACCEL/DECEL {got}", got == w)
    for keys, which in ((("trig2", "trig12"), 2), (("trig4", "trig12"), 4)):
        for k in keys:
            p.key(k, True, 300)
        c = p.long(sym["mu_s"] + 40)
        for k in keys:
            p.key(k, False, 200)
        got = (c & 15, c >> 12 & 7, c >> 15 & 1, c >> 4 & 15)
        check(f"config: {'+'.join(keys)} -> SCRAMBLE in 16ths {got}", got == (5, which, 1, 3))


def part_fxkeys(p, sym):
    """the six's ColdFire half on its keys: LP DOWN held, HP BUILD added, both let go (mfx_s: h, flags, lp_t)"""
    st = lambda: struct.unpack(">iii", p.peek(sym["mfx_s"], 12))
    p.key("trig1", True, 300)
    a = st()
    p.key("trig3", True, 300)
    b = st()
    p.key("trig1", False, 80)
    p.key("trig3", False, 200)
    c = st()
    check(f"fxkeys: LP DOWN held -> h, flags, sweep {a}; HP BUILD added -> {b}; both let go -> {c}",
          a[0] == 0x7FFF and a[1] == 1 and a[2] > 50 and b[0] == 0x7FFF and b[1] == 3 and b[2] > a[2]
          and c == (0, 0, 0))


def part_mocktron(p, sym, scen):
    """MOCKTRON's GAIN 33 clicks down from 0 dB (three are the detent's): -6.2 dB on the whole bus"""
    M = sym["mk_s"]
    gain = lambda: struct.unpack(">i", p.peek(M + MK_V + 16, 4))[0]
    p.tap("mixer", 500)
    p.tap("mixer", 800)
    p.knob(4, -33, 400)
    g = gain()
    p.tap("no", 400)
    fr = scen(0, 0, 0, 0, -1, 0xFF)
    want = 10 ** ((33 - 64) * 0.2 / 20)
    for w, side in ((2, "L"), (3, "R")):                    # each channel's block ($c00, $c40)
        num = den = 0
        for i in range(LAG, len(fr)):
            ref = sum(stems(fr[i - LAG])[w - 2])
            num, den = num + fr[i][w] * ref, den + ref * ref
        k = num / max(1, den)
        d = max(abs(fr[i][w] - k * sum(stems(fr[i - LAG])[w - 2])) for i in range(LAG, len(fr)))
        check(f"mocktron: GAIN at {g} (-6.2 dB): MAIN {side} a frame late = {k:.4f} x the stems' sum (worst {round(d)})",
              g == 33 and abs(k - want) < 0.01 and d <= 40)
    cue(fr, "MOCKTRON's GAIN -6.2 dB")
    p.tap("mixer", 500)
    p.tap("mixer", 800)
    p.knob(4, 31, 400)
    g = gain()
    p.tap("no", 400)
    check(f"mocktron: GAIN back at {g} (0 dB)", g == 64)


def cue(fr, tag):
    """the cue pair (words 4/5) against the MAIN pair (2/3) of the same sample, by place in the frame"""
    m = [f[2] for f in fr]
    c = [f[4] for f in fr]
    k = sum(a * b for a, b in zip(m, c)) / max(1, sum(a * a for a in m))
    by = [0] * 16
    for i, (a, b) in enumerate(zip(m, c)):
        by[i % 16] = max(by[i % 16], abs(b - k * a))
    check(f"cue: {tag}: cue = {k:.4f} x MAIN at every place of the frame (worst by place {[round(x) for x in by]})",
          max(by) <= 2 and k > 0.1)


def part_keys(p, sym):
    S = sym["msb_s"]
    p.poke(S + S_MASK, struct.pack(">i", 0x01))             # MASHUP takes track 1 only
    p.key("func", True, 300)
    for _ in range(6):                                       # the first DOWN opens the list at TRACKS
        p.key("down", True, 80)
        p.key("down", False, 250)
    p.key("func", False, 400)
    mode = p.long(TMODE)
    check(f"keys: FUNC + DOWN x6 -> the trig mode is MASHUP's (5): {mode}", mode == 5)
    p.cmd("audio start tracks")
    fr = []
    for _ in range(80):                                      # to track 1's kick, then 1/8 held
        p.run(50)
        fr += p.frames(24)
        if any(abs(f[8]) > 3000 for f in fr[-2400:]):
            break
    p.run(60)
    fr += p.frames(24)
    p.key("trig11", True, 2000)
    held = struct.unpack(">H", p.peek(sym["mu_held"], 2))[0]
    p.key("trig11", False, 300)
    fr += p.frames(24)
    t1 = [f[8] for f in fr]
    res = [fr[i][2] - sum(fr[i - LAG][10 + 2 * k] for k in range(7)) for i in range(LAG, len(fr))]

    def onsets(x, thr=3000):
        on, quiet = [], 3000
        for i, v in enumerate(x):
            if abs(v) > thr and quiet > 2000:
                on.append(i)
            quiet = quiet + 1 if abs(v) < thr // 4 else 0
        return on
    s_on, r_on = onsets(t1), [i + LAG for i in onsets(res)]
    gaps = [b - a for a, b in zip(r_on, r_on[1:])]
    check(f"keys: 1/8 held (mu_held {held:#06x}): track 1's kick at {s_on[:1]}, out at {r_on[:9]} (gaps {gaps[:8]})",
          held == 1 << 10 and s_on and r_on and r_on[0] == s_on[0] + LAG and len(gaps) >= 6
          and all(g == 11024 for g in gaps[:6]))


def part_page(p, sym, lcd):
    S, M = sym["msb_s"], sym["mk_s"]
    import lcd_view
    win = lambda: struct.unpack(">I", p.peek(S + S_WIN, 4))[0]
    mkwin = lambda: struct.unpack(">I", p.peek(M + MK_WIN, 4))[0]
    mixer = lambda: struct.unpack(">I", p.peek(0x460E7424, 4))[0]

    def shot(name):
        if not lcd.is_file():
            return
        rows = lcd_view.screen(lcd.read_bytes())
        lcd_view.png(rows, OUT / f"page_{name}.png")
        (OUT / f"page_{name}.txt").write_text(lcd_view.term(rows) + "\n")
        lit = sum(1 for r in rows for v in r if v)
        check(f"page: {name}'s window drawn ({lit} pixels lit)", lit > 400)

    p.tap("mixer", 500)
    m1 = mixer()
    p.tap("no", 500)
    check(f"page: NO in the MIXER ({m1:#x}) closes it ({mixer():#x}) and opens nothing "
          f"(MOCKTRON {mkwin():#x}, tracks {win():#x})", m1 != 0 and mixer() == 0 and mkwin() == 0 and win() == 0)
    p.tap("mixer", 500)
    p.tap("mixer", 800)
    check(f"page: [MIX] twice -> MOCKTRON ({mkwin():#x})", mkwin() != 0 and win() == 0)
    shot("mocktron")
    p.tap("yes", 800)
    check(f"page: YES -> the tracks ({win():#x}), MOCKTRON closed ({mkwin():#x})", win() != 0 and mkwin() == 0)
    p.poke(S + S_MASK, struct.pack(">i", 0xFF))
    p.tap("t2")
    p.tap("t5")
    p.run(300)
    mask = struct.unpack(">i", p.peek(S + S_MASK, 4))[0]
    check(f"page: TRACK 2 and 5 out -> mask {mask:#04x}", mask == 0xED)
    shot("tracks")
    p.tap("yes", 800)
    check(f"page: YES -> MOCKTRON again ({mkwin():#x}), the tracks closed ({win():#x})", mkwin() != 0 and win() == 0)
    p.tap("no", 500)
    check(f"page: NO -> closed (MOCKTRON {mkwin():#x}, tracks {win():#x})", mkwin() == 0 and win() == 0)
    p.tap("mixer", 500)
    p.tap("mixer", 800)
    o = mkwin()
    p.tap("mixer", 500)
    nv = p.peek(NV_TRK, 3)
    check(f"page: [MIX] closes MOCKTRON ({o:#x} -> {mkwin():#x}); battery RAM {nv.hex()}",
          o != 0 and mkwin() == 0 and mixer() == 0 and nv == bytes([0x54, 0xED, (0x54 + 0xED) & 0xFF]))


def main():
    remix = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("REMIX", "")
    print(f"verify_mashbus: {remix}")
    if not EMU.is_file() or not IMAGE.is_file():
        print("  [SKIP] no port or no image (make emu-cf, make bus)")
        return 0
    sym = symbols()
    if "msb_test" not in sym:
        print("  [SKIP] MASHBUS is not in this image")
        return 0
    project = os.environ.get("OT_PROJECT")
    if not project:
        print("  [SKIP] OT_PROJECT unset (tools/hw/ot_fresh.py makes one)")
        return 0
    r = subprocess.run([sys.executable, str(ROOT / "modules/mashbus/gen.py"), "--check"], capture_output=True, text=True)
    check("generated: mashbus.asm is what gen.py makes", r.returncode == 0, r.stdout.strip() + r.stderr.strip())
    OUT.mkdir(parents=True, exist_ok=True)
    import stems_fixture
    fx = stems_fixture.build8(project)
    lcd = OUT / "screen.lcd"
    p = boot(fx, "live", lcd)
    try:
        p.tap("play")
        p.run(500)
        scen = part_live(p, sym, True)
        part_mocktron(p, sym, scen)
        part_six(p, sym, scen)
        part_keys(p, sym)
        part_config(p, sym)
        part_fxkeys(p, sym)
        part_page(p, sym, lcd)
    finally:
        p.quit()
    print(f"verify_mashbus: {len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
