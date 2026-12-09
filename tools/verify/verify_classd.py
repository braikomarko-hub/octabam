#!/usr/bin/env python3
"""CLASS D render gates: the assembled module against its bit-exact model,
and the model against the idea in floating point.

Renders the module straight through dsp_host (the render-gate shape: the id
and the slots come from the manifest, the entry points are checked against
SEND's).

Gates:
  generated     -> classd.asm is what the template and the manifest make
  bit-exact     -> the dump's code equals modules/classd/classd_ref.fixed():
                   defaults, every knob at both ends, carriers low, middle and
                   high, a split block, LFO-dirty page words, stereo (L != R)
  payload B     -> the same words in the other core's payload, and in the FX2
                   position's state block, bit for bit
  guard         -> dsp_host's -guard: no write outside the frame and the state
  passthrough   -> MIX 0: exact with every other knob at an extreme
  silence       -> silence in, exact zeros out at OSC 0, whatever the rest
  the float     -> the render against classd_ref.ClassD within rounding
  the carrier   -> OSC 127 on silence: a square at FREQ's note, to the cent
  the VCA       -> a tone through a high carrier comes out at its own level;
                   LEVL 64 is 6 dB down; DRIV 127 flattens it
  the sidebands -> a carrier in the audio range puts energy at carrier +-
                   tone that a high carrier does not
  every knob    -> renders without dsp_host dying

    python3 tools/verify/verify_classd.py [--image out/mainos_bus.bin]

With --image every gate runs on a built image's own two payloads, the module where that remix placed it.
"""
import importlib.util
import math
import pathlib
import struct
import subprocess
import tempfile
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1])); import toolpath  # noqa: E402,F401

ROOT = pathlib.Path(__file__).resolve().parents[2]
FRAMES = 16
_spec = importlib.util.spec_from_file_location("classd_ref", ROOT / "modules/classd/classd_ref.py")
REF = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(REF)
FS = int(REF.FS)
DEFAULTS = dict(REF.DEFAULTS)
FAILS = []


def check(label, ok, detail=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        FAILS.append(label)


def q23(x):
    return [max(-(1 << 23), min((1 << 23) - 1, int(round(s * (1 << 23))))) for s in x]


def knobs(**kw):
    k = dict(DEFAULTS); k.update(kw); return k


def fl(x):
    return np.asarray(x, float) / (1 << 23)


def level_db(x):
    return 10 * np.log10(max(float(np.mean(fl(x) ** 2)), 1e-30))


def bin_db(x, f):
    """the level of the component at f (a Hann window, the peak within +-3 bins), dB re full scale"""
    x = fl(x); n = len(x)
    sp = np.abs(np.fft.rfft(x * np.hanning(n))) / (n / 4)
    k = int(round(f * n / FS))
    return 20 * math.log10(max(float(sp[max(k - 3, 0):k + 4].max()), 1e-15))


def run_gates(render, dirty_words=True):
    """render(left_q23, knobs, split=0, pfrac=0, right=None) -> (L, R)"""
    rng = np.random.default_rng(5)
    N = FRAMES * 900
    t = np.arange(N) / FS
    noise = q23(rng.uniform(-0.9, 0.9, N))
    sine = q23(0.6 * np.sin(2 * np.pi * 110 * t))
    hot = q23(0.99 * np.sin(2 * np.pi * 333 * t))

    print("bit-exact against classd_ref.fixed():")
    cases = [("defaults (FREQ 127: the carrier out of hearing), noise", noise, knobs(), 0, 0),
             ("FREQ 127 DRIV 100 LEVL 80 OSC 127 TONE 70, sine", sine, knobs(DRIV=100, LEVL=80, OSC=127, TONE=70), 0, 0),
             ("FREQ 57 (A, 220 Hz), sine", sine, knobs(FREQ=57), 0, 0),
             ("FREQ 0 DRIV 127 OSC 127, sine", sine, knobs(FREQ=0, DRIV=127, OSC=127), 0, 0),
             ("FREQ 126 LEVL 1 TONE 0 MIX 1, noise", noise, knobs(FREQ=126, LEVL=1, TONE=0, MIX=1), 0, 0),
             ("FREQ 81 (the cap's edge) DRIV 64 OSC 64 TONE 90, full-scale sine", hot, knobs(FREQ=81, DRIV=64, OSC=64, TONE=90), 0, 0),
             ("FREQ 82 LEVL 0, noise", noise, knobs(FREQ=82, LEVL=0), 0, 0),
             ("FREQ 100 DRIV 30 MIX 70, noise, split 5", noise, knobs(FREQ=100, DRIV=30, MIX=70), 5, 0),
             ("LFO-dirty page words ($a5), FREQ 69 DRIV 50 OSC 20 TONE 80 MIX 100, noise", noise,
              knobs(FREQ=69, DRIV=50, OSC=20, TONE=80, MIX=100, LEVL=90), 0, 0xA5),
             ("stereo: noise L, sine R, FREQ 45 DRIV 80", (noise, sine), knobs(FREQ=45, DRIV=80), 0, 0),
             ("stereo: sine L, silence R, FREQ 60 OSC 127 TONE 60", (sine, [0] * N), knobs(FREQ=60, OSC=127, TONE=60), 0, 0)]
    cases += [(f"FREQ {n}, sine", sine, knobs(FREQ=n, DRIV=20), 0, 0) for n in (1, 12, 36, 48, 72, 96, 110, 120)]
    for label, sig, kn, split, pfrac in cases:
        if pfrac and not dirty_words:
            print(f"  [info] {label}: skipped -- this dsp_host has no -pword")
            continue
        sl, sr = sig if isinstance(sig, tuple) else (sig, None)
        L, R = render(sl, kn, split=split, pfrac=pfrac, right=sr)
        words = REF.page_words(**kn, frac=pfrac)
        mL, mR, _ = REF.fixed(sl[:len(L)], (sr if sr is not None else sl)[:len(R)], words)
        d = max(max(abs(a - b) for a, b in zip(L, mL)), max(abs(a - b) for a, b in zip(R, mR)))
        check(f"{label}: max |dsp - model| = {d} LSB", d == 0)

    print("payload B, the FX2 position, and the guard:")
    kn = knobs(FREQ=64, DRIV=70, OSC=40, TONE=90, MIX=110, LEVL=100)
    words = REF.page_words(**kn)
    for label, kw in (("payload B", dict(payload="B")), ("payload A, the FX2 position's state block", dict(slot=5)),
                      ("payload B, the FX2 position's state block", dict(payload="B", slot=5))):
        L, R = render(noise, kn, right=sine, **kw)
        mL, mR, _ = REF.fixed(noise[:len(L)], sine[:len(R)], words)
        d = max(max(abs(a - b) for a, b in zip(L, mL)), max(abs(a - b) for a, b in zip(R, mR)))
        check(f"{label}: max |dsp - model| = {d} LSB", d == 0)
    for payload in "AB":
        ok, log = render(noise, kn, right=sine, payload=payload, guard=True)
        check(f"payload {payload} -guard: no write outside the frame and the instance's state", ok, "" if ok else log)

    print("passthrough and silence:")
    L, R = render(noise, knobs(MIX=0, FREQ=40, DRIV=127, OSC=127, LEVL=127, TONE=30))
    check("MIX 0: exact with every other knob at an extreme", L == noise[:len(L)] and R == noise[:len(R)])
    for kn in (knobs(), knobs(FREQ=57, DRIV=127), knobs(FREQ=0, TONE=0), knobs(FREQ=100, DRIV=64, LEVL=64, MIX=64)):
        L, R = render([0] * (FRAMES * 300), kn)
        check(f"silence in -> exact zeros out, OSC 0 ({' '.join(f'{k} {v}' for k, v in kn.items() if DEFAULTS[k] != v) or 'defaults'})",
              max(abs(v) for v in L + R) == 0)

    print("against the idea in floating point (classd_ref.ClassD):")
    for label, sig, kn in (("FREQ 57 DRIV 40, sine", sine, knobs(FREQ=57, DRIV=40)),
                           ("FREQ 100 DRIV 90 OSC 50 TONE 80, noise", noise, knobs(FREQ=100, DRIV=90, OSC=50, TONE=80)),
                           ("defaults, noise", noise, knobs())):
        L, R = render(sig, kn)
        inc = REF.block(REF.page_words(**kn))["inc"] / (1 << 23)
        fL, fR = REF.ClassD(**kn, inc=inc).run(fl(sig[:len(L)]), fl(sig[:len(R)]))
        err = float(np.sqrt(np.mean((fl(L) - fL) ** 2)))
        ref = float(np.sqrt(np.mean(fL ** 2)))
        check(f"{label}: rms error {20 * math.log10(max(err, 1e-12) / ref):.1f} dB under the signal", err < ref * 10 ** (-40 / 20))

    print("the carrier (OSC 127 on silence):")
    n = FRAMES * 4096
    for note in (33, 57, 69, 93):
        L, _ = render([0] * n, knobs(FREQ=note, OSC=127))
        x = fl(L)
        sp = np.abs(np.fft.rfft(x * np.hanning(len(x))))
        k = int(np.argmax(sp[1:])) + 1
        a, b, c = sp[k - 1], sp[k], sp[k + 1]                      # a parabola through the peak (log)
        la, lb, lc = math.log(a), math.log(b), math.log(c)
        f = (k + 0.5 * (la - lc) / (la - 2 * lb + lc)) * FS / len(x)
        cents = 1200 * math.log2(f / REF.note_hz(note))
        check(f"FREQ {note}: a square at {f:.2f} Hz ({REF.note_hz(note):.2f} wanted, {cents:+.1f} cents), "
              f"{level_db(L):+.1f} dBFS", abs(cents) < 3 and level_db(L) > -3.0)

    print("the VCA (a 200 Hz tone at -12 dBFS; 200 Hz is no multiple of a carrier's note):")
    n = FRAMES * 2048
    tt = np.arange(n) / FS
    tone = q23(10 ** (-12 / 20) * np.sin(2 * np.pi * 200 * tt))
    for note in (127, 110, 93, 69):
        L, _ = render(tone, knobs(FREQ=note))
        d = bin_db(L[4096:], 200) - bin_db(tone[4096:], 200)
        check(f"through FREQ {note}: {d:+.2f} dB at 200 Hz", abs(d) < 0.5)
    L0, _ = render(tone, knobs())
    check("FREQ 127, everything else at rest: the tone itself to a bit or two",
          max(abs(a - b) for a, b in zip(L0[4096:], tone[4096:])) <= 4096,
          f"max |out - in| = {max(abs(a - b) for a, b in zip(L0[4096:], tone[4096:]))} LSB after the filter settles")
    for note in (127, 93):
        La, _ = render(tone, knobs(FREQ=note))
        Lb, _ = render(tone, knobs(FREQ=note, LEVL=64))
        d = bin_db(Lb[4096:], 200) - bin_db(La[4096:], 200)
        check(f"LEVL 64 at FREQ {note}: {d:+.2f} dB (want -5.95)", abs(d + 5.95) < 0.3)
    L2, _ = render(tone, knobs(FREQ=127, DRIV=127))
    x = fl(L2[4096:])
    crest = float(np.max(np.abs(x)) / np.sqrt(np.mean(x ** 2)))
    check(f"DRIV 127 at FREQ 127: the tone flattened (crest factor {crest:.2f}; a sine's is 1.41, a square's 1.00)", crest < 1.15)
    L2, _ = render(tone, knobs(FREQ=93, DRIV=127))
    check(f"DRIV 127 at FREQ 93: never past full scale (peak {float(np.max(np.abs(fl(L2)))):.3f})", float(np.max(np.abs(fl(L2)))) <= 1.0)
    L3, _ = render(tone, knobs(FREQ=127, TONE=0))
    L4, _ = render(q23(10 ** (-12 / 20) * np.sin(2 * np.pi * 5000 * tt)), knobs(FREQ=127, TONE=40))
    check(f"TONE 40: a 5 kHz tone {bin_db(L4[4096:], 5000) + 12:+.1f} dB", bin_db(L4[4096:], 5000) + 12 < -6)
    check(f"TONE 0: a 200 Hz tone {bin_db(L3[4096:], 200) + 12:+.1f} dB", bin_db(L3[4096:], 200) + 12 < -12)

    print("the sidebands (the 200 Hz tone, the carrier at FREQ 93 = 1,760 Hz): a three-level stage puts them")
    print("around twice the carrier and leaves nothing at the carrier; OSC brings the carrier back:")
    fc = REF.note_hz(93)
    La, _ = render(tone, knobs(FREQ=93))
    Lb, _ = render(tone, knobs(FREQ=127))
    for f in (2 * fc - 200, 2 * fc + 200):
        a, b = bin_db(La[4096:], f), bin_db(Lb[4096:], f)
        check(f"{f:.0f} Hz: {a:+.1f} dBFS with the carrier there, {b:+.1f} with it out of hearing", a > -20 and a > b + 30)
    check(f"the carrier itself, {fc:.0f} Hz, at OSC 0: {bin_db(La[4096:], fc):+.1f} dBFS", bin_db(La[4096:], fc) < -60)
    Lc, _ = render(tone, knobs(FREQ=93, OSC=127))
    check(f"and at OSC 127: {bin_db(Lc[4096:], fc):+.1f} dBFS (a square's fundamental is +2.1)", bin_db(Lc[4096:], fc) > -1.0)
    Ld, _ = render(q23(0.9 * np.sin(2 * np.pi * 200 * tt)), knobs(FREQ=57, DRIV=127, OSC=127))
    check(f"nothing past full scale at any setting tried (peak {max(float(np.max(np.abs(fl(v)))) for v in (La, Lc, Ld)):.4f})",
          max(float(np.max(np.abs(fl(v)))) for v in (La, Lc, Ld)) <= 1.0)

    ok = True
    for name in REF.SLOTS:
        for v in (0, 1, 63, 64, 126, 127):
            try:
                render(noise[:FRAMES * 40], knobs(**{name: v}))
            except SystemExit:
                ok = False
    check("every knob at its ends", ok)
    return FAILS


def dsp_host_render(image=None):
    """image: a built main-OS image (out/mainos_bus.bin). Its two payloads are dumped and the module is rendered
    where that image has it, through that image's dispatch tables; else the scratch dump audition.py builds."""
    from remix import registry
    import send_probe
    mod = registry.by_name("classd")
    send = registry.by_name("send")
    K = mod.knob_map()
    host = "vendor/dsp56300/build/source/dsp_host/dsp_host"
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="clsdgate."))   # per process (TRAPS: trap-tmp-race)
    ctx = None
    if image:
        import dsp_modmap
        img = pathlib.Path(image).read_bytes()
        mem, memb = str(tmp / "image_A.mem"), str(tmp / "image_B.mem")
        dsp_modmap.dumpmem(img, ["A", mem]); dsp_modmap.dumpmem(img, ["B", memb])
        # an image with OCTA303 SEAM: dsp_host's search for the frame-context setup stops at the seam's hook;
        # the bounds verify_mushrm and verify_dirty_state give it
        ctx = {"A": "372,39b,53e", "B": "17a,1a1,333"}
        print(f"dumps from {image}")
    else:
        mem = f"out/dsp/_audition_{mod.name}_A.mem"
        memb = f"out/dsp/_audition_{mod.name}_B.mem"
        pathlib.Path(mem).unlink(missing_ok=True)
        subprocess.run([sys.executable, "tools/remix/audition.py", mod.name, "out/dry/drums_110.wav"],
                       capture_output=True)
        if not pathlib.Path(mem).exists():
            sys.exit(f"no {mem} -- build it first:\n  python3 tools/remix/audition.py {mod.name} out/dry/drums_110.wav")
    init, proc = send_probe.entry_points(mem, mod.menu.fx2_id)
    if (init, proc) == send_probe.entry_points(mem, send.menu.fx2_id):
        sys.exit(f"fx id 0x{mod.menu.fx2_id:02x} resolves to SEND's entry points -- classd is NOT in this dump")
    print(f"entries from dispatch tables: init=P:0x{init:04x} proc=P:0x{proc:04x}")
    entb = send_probe.entry_points(memb, mod.menu.fx2_id) if pathlib.Path(memb).exists() else None
    if entb is None or entb == send_probe.entry_points(memb, send.menu.fx2_id):
        sys.exit(f"classd is not in payload B's dump {memb}")
    print(f"payload B: init=P:0x{entb[0]:04x} proc=P:0x{entb[1]:04x}")

    def render(samples, kn, split=0, pfrac=0, right=None, payload="A", guard=False, slot=1):
        m, (i_, p_) = (mem, (init, proc)) if payload == "A" else (memb, entb)
        n = len(samples) - len(samples) % FRAMES
        src, out = tmp / "in.raw", tmp / "out.raw"
        if right is None:
            src.write_bytes(b"".join(struct.pack("<i", m) for m in samples[:n]))
        else:                                       # interleaved L, R (dsp_host -stereo)
            src.write_bytes(b"".join(struct.pack("<ii", a, b) for a, b in zip(samples[:n], right[:n])))
        pv = [0] * 12
        for name, v in kn.items():
            pv[K[name]] = v
        cmd = [host, "-mem", m, "-init", f"{i_:x}", "-proc", f"{p_:x}",
               "-inst", "1", "-r7", str(slot), "-alloc", "0", "-inmask", "1",
               "-frames", str(FRAMES), "-blocks", str(n // FRAMES),
               "-in", str(src), "-out", str(out),
               "-params", ",".join(str(x) for x in pv)]
        if right is not None:
            cmd += ["-stereo"]
        if split:
            cmd += ["-split", str(split)]
        if pfrac:
            cmd += ["-pword", ",".join(f"0:{K[nm]:x}={((kn[nm] & 0x7f) << 16) | (pfrac << 8):x}" for nm in REF.SLOTS)]
        if guard:
            cmd += ["-guard"]
        if ctx:
            cmd += ["-ctx", ctx[payload]]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit(f"dsp_host failed for {kn}:\n{r.stdout}\n{r.stderr}")
        if guard:
            log = r.stdout + r.stderr
            return "guard clean" in log and ", 0 stray write regions" in log, log.strip()[-200:]
        w = struct.unpack(f"<{len(out.read_bytes()) // 4}i", out.read_bytes())
        return list(w[0::2])[:n], list(w[1::2])[:n]
    return render


def main():
    r = subprocess.run([sys.executable, "modules/classd/generate_asm.py", "--check"],
                       capture_output=True, text=True)
    check("classd.asm is generated from the template and the manifest", r.returncode == 0,
          (r.stdout + r.stderr).strip())
    src = pathlib.Path("tools/harness/dsp_host/dsp_host.cpp")
    dirty = src.exists() and "-pword" in src.read_text()
    image = None
    if "--image" in sys.argv:
        i = sys.argv.index("--image")
        image = sys.argv[i + 1] if i + 1 < len(sys.argv) else "out/mainos_bus.bin"
    fails = run_gates(dsp_host_render(image), dirty_words=dirty)
    if fails:
        sys.exit(f"verify_classd: {len(fails)} gate(s) failed")
    print("verify_classd: all gates pass")


if __name__ == "__main__":
    main()
