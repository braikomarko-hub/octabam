#!/usr/bin/env python3
"""MASHBUS under the port: the master bus on core 0 (P:$2d5) and its ColdFire half.

    OT_PROJECT=<dir> python3 tools/verify/verify_mashbus.py REMIX

The fixture is stems_fixture.build8 on OT_PROJECT: eight FLEX tracks, each its own sound, a trig on step
1, tracks 2 and 4 at other levels. `audio start tracks` gives each sample's ESAI words (MAIN after the bus,
the cue pair) and the eight stems tapped at P:$2d5 (before it). The bus runs one frame late, so MAIN at
sample i is the bus of sample i - 16.

  generated  modules/mashbus/gen.py --check: mashbus.asm is what the template, FET76 and VCA160 make
  idle       MAIN against the sum of the stems (each stem truncated on its own: within 8); the tracks'
             MAIN gains differ (STEM REC's mirror)
  cue        the cue pair is the MAIN pair times one factor at every place of the frame, the bus idle and
             both stages on: the cue mix after msb_main is never late
  mash       MASHUP's block held through the gate's seam (msb_test): the chosen tracks replaced by M,
             the others exact; no tracks; half a share
  keys       FUNC + DOWN to MASHUP, track 1 chosen, 1/8 held just after its kick: the kick again every
             11,024 samples (1/8 at 120 BPM, as Robbie's), the first a frame after the stem's
  page       [MIX] twice: the window; TRACK 2 and 5 out; knob A +3, F +20; YES: VCA160, knob A -10,
             D +40; NO: closed; the battery RAM holds them
  stages     transport stopped, the block's M stepped through five levels: FET76 and VCA160 on the bus,
             each sample against modules/fet76/fet76_ref.fixed and modules/vca160/vca160_ref.fixed, a frame
             late
SKIPs without the port, the module or OT_PROJECT.
"""
from __future__ import annotations

import copy
import importlib.util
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
NV = 0x100F85F0
KEYS = {"no": (0x26, 2), "yes": (0x26, 1), "mixer": (0x26, 0), "play": (0x25, 0), "func": (0x25, 5),
        "down": (0x24, 0), **{f"t{k + 1}": (0x22, k) for k in range(8)},
        **{f"trig{k + 1}": (0x20 + k // 8, k % 8) for k in range(16)}}
# msb_s (mashbus.c, 2-byte aligned): f[7] @0, v[7] @7, mask @14, ready @18, win @22, layer @26, page @30
S_F, S_V, S_MASK, S_WIN, S_PAGE = 0, 7, 14, 22, 30
LAG = 16                                # the bus: one frame late
LEVELS = [(14000, -9000), (-26000, 20000), (3000, -2500), (30000, -31000), (0, 0)]
FAILS = []


def check(label, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        FAILS.append(label)


def load(name, path):
    sp = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(m)
    return m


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
    p.poke(S + S_F + 5, bytes([127]))                      # both stages on
    p.poke(S + S_V + 4, bytes([127]))
    fr = scen(0, 0, 0, 0, -1, 0xFF)
    cue(fr, "FET76 and VCA160 on")
    p.poke(S + S_F + 5, bytes([0]))
    p.poke(S + S_V + 4, bytes([0]))
    p.poke(T, struct.pack(">iiiii", 0, 0, 0, 0, -1))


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
    S = sym["msb_s"]
    import lcd_view
    st = lambda: p.peek(S, 34)
    p.tap("mixer", 500)
    p.tap("mixer", 800)
    s = st()
    win = struct.unpack(">I", s[S_WIN:S_WIN + 4])[0]
    check(f"page: [MIX] twice -> the window ({win:#x})", win != 0)
    p.poke(S + S_MASK, struct.pack(">i", 0xFF))
    p.tap("t2")
    p.tap("t5")
    p.knob(0, 3)
    p.knob(5, 20)
    p.run(300)
    s = st()
    mask = struct.unpack(">i", s[S_MASK:S_MASK + 4])[0]
    check(f"page: TRACK 2 and 5 out -> mask {mask:#04x}; FET76 INPT 64+3, MIX 0+20 -> {list(s[S_F:S_F + 7])}",
          mask == 0xED and s[S_F] == 67 and s[S_F + 5] == 20)
    if lcd.is_file():
        rows = lcd_view.screen(lcd.read_bytes())
        lcd_view.png(rows, OUT / "page_fet76.png")
        (OUT / "page_fet76.txt").write_text(lcd_view.term(rows) + "\n")
        lit = sum(1 for r in rows for v in r if v)
        check(f"page: the window drawn ({lit} pixels lit)", lit > 400)
    p.tap("yes", 400)
    p.knob(0, -10)
    p.knob(3, 40)
    s = st()
    page = struct.unpack(">i", s[S_PAGE:S_PAGE + 4])[0]
    check(f"page: YES -> VCA160 (page {page}); THRS 96-10, MIX 0+40 -> {list(s[S_V:S_V + 7])}",
          page == 1 and s[S_V] == 86 and s[S_V + 4] == 40)
    if lcd.is_file():
        rows = lcd_view.screen(lcd.read_bytes())
        lcd_view.png(rows, OUT / "page_vca160.png")
    p.tap("no", 400)
    s = st()
    nv = p.peek(NV, 13)
    want = bytes([0x42, 67, 64, 100, 64, 20, 86, 50, 64, 40, 3, 0xED])
    check(f"page: NO -> closed ({struct.unpack('>I', s[S_WIN:S_WIN + 4])[0]:#x}); battery RAM {nv.hex()}",
          struct.unpack(">I", s[S_WIN:S_WIN + 4])[0] == 0 and nv[:12] == want and nv[12] == sum(want) & 0xFF)


def part_stages(fx, sym, tag, fset, vset):
    """transport stopped (MAIN 0): M stepped through LEVELS, the bus input g M exactly, the output each
    sample against the models one sample late"""
    F = load("fet76_ref", ROOT / "modules/fet76/fet76_ref.py")
    V = load("vca160_ref", ROOT / "modules/vca160/vca160_ref.py")
    T, S = sym["msb_test"], sym["msb_s"]
    p = boot(fx, f"stages_{tag}")
    try:
        p.poke(S + S_F, bytes(fset))
        p.poke(S + S_V, bytes(vset))
        p.poke(S + S_MASK, struct.pack(">i", 0xFF))
        p.poke(T, struct.pack(">iiiii", 1, 0x7FFF, 0, 0, -1))
        p.run(300)
        p.cmd("audio start main")
        for l, r in LEVELS:
            p.poke(T + 8, struct.pack(">ii", l, r))
            p.run(250)
        out = p.frames(2)
    finally:
        p.quit()
    fw = fset[5] and F.page_words(INPT=fset[0], OUTP=fset[1], ATK=fset[2], REL=fset[3], RATI=fset[4],
                                  MIX=fset[5], REV=fset[6])
    vw = vset[4] and V.page_words(THRS=vset[0], RATI=vset[1], OUT=vset[2], KEY=0, MIX=vset[4], KNEE=vset[6])

    class Chain:
        def __init__(self):
            self.sf, self.sv = (F.init_state() if fw else None), None

        def step(self, x):
            L, R = [x[0]], [x[1]]
            if fw:
                L, R, self.sf = F.fixed(L, R, fw, state=self.sf)
            if vw:
                L, R, self.sv = V.fixed(L, R, vw, state=self.sv)
            return L[0] >> 8, R[0] >> 8

    bus = lambda c: ((0x7FFFFF * (c[0] << 8)) >> 23, (0x7FFFFF * (c[1] << 8)) >> 23)   # g M on MAIN 0

    def walk(out):
        ch, lev, cur, bounds, good, bad, i = Chain(), 0, (0, 0), [], 0, 0, LAG
        while i < len(out) and bad <= 20:
            t = copy.deepcopy(ch)
            if t.step(bus(cur)) == out[i]:
                ch, i, good = t, i + 1, good + 1
                continue
            if lev < len(LEVELS):                            # the block's next level arrived here
                cur, lev = LEVELS[lev], lev + 1
                bounds.append(i)
                t = copy.deepcopy(ch)
                if t.step(bus(cur)) == out[i]:
                    ch, i, good = t, i + 1, good + 1
                    continue
            ch, i, bad = t, i + 1, bad + 1
        return good, bad, lev, bounds

    # MAIN R may sit a sample off MAIN L in the port's records on some hosts (framing): the walk is
    # taken with R at -1, 0 and +1 and the one that holds is reported
    tries = []
    for o in (0, 1, -1):
        sh = [(out[i][0], out[i + o][1]) for i in range(1, len(out) - 1)]
        tries.append((walk(sh), o))
    (good, bad, lev, bounds), o = max(tries, key=lambda t: (t[0][0] - 1000 * t[0][1]))
    if o:
        print(f"  [info] stages {tag}: MAIN R at {o:+d} samples against MAIN L in the port's records")
    gaps = [b - a for a, b in zip(bounds, bounds[1:])]
    check(f"stages {tag}: {good} samples equal the models, {bad} not; the levels {gaps} samples apart",
          bad == 0 and lev == len(LEVELS) and good > 40000 and all(g % 16 == 0 for g in gaps))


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
        part_live(p, sym, True)
        part_keys(p, sym)
        part_page(p, sym, lcd)
    finally:
        p.quit()
    part_stages(fx, sym, "FET76 ALL BLUE, VCA160 inf:1 OVER", [100, 70, 127, 20, 4, 127, 1], [40, 100, 70, 0, 127, 0, 1])
    part_stages(fx, sym, "FET76 alone, defaults", [64, 64, 100, 64, 3, 127, 0], [96, 50, 64, 0, 0, 0, 0])
    print(f"verify_mashbus: {len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
