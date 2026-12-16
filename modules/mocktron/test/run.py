"""Assemble mocktron.asm, run it frame by frame on gestalt's gs_host (the dsp56300 emulator), compare
with the float reference (the same quantised coefficients and parameters).

    python3 run.py
"""
import math, subprocess, sys, pathlib, struct
import numpy as np
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent)); import gen
ASM = "/home/claude/ext/octabam/vendor/dsp56300/build/source/dsp_host/dsp_asm"
HOST = HERE.parents[1] / "gestalt/test/gs_host"
ORG, PTAB = 0x2000, 0x3000
PRE = 8                     # frames before the audio: every message heard once


def build():
    r = subprocess.run([ASM, "-in", str(HERE.parent / "mocktron.asm"), "-org", "%x" % ORG, "-out", str(HERE / "mk.bin")],
                       capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-2000:]); sys.exit(1)
    (HERE / "pt.bin").write_bytes(bytes(3))


def knobs_of(**k):
    d = dict(gen.DEF); d.update(k); return d


def ck(h): return sum(h) & 255


def encode(K):
    """The ColdFire's two messages (halfwords $37..$3f), as mocktron.c sends them."""
    c = gen.filt_words(K["lc"], K["low"], K["high"])
    fd = [w >> 8 for w in c] + [(c[0] & 255) << 8 | (c[1] & 255), (c[2] & 255) << 8 | (c[3] & 255), (c[4] & 255) << 8]
    d = K["drive"]
    Gm, k, ig, b, sb = gen.drive_params(d) if d else (0.5, 0, 0, 0, 0)
    cc, kn, q4 = gen.safety_params(K["safety"]) if K["safety"] else (0, 0.7, 0.3)
    og4 = min(10 ** (gen.db_of(K["gain"]) / 20) / 4, 0.99998)
    md = [gen.u16(min(Gm, 0.99998)), gen.u16(min(ig, 0.99998)), gen.s16(b), gen.s16(sb), gen.u16(og4),
          gen.u16(cc), gen.u16(kn), gen.u16(min(q4, 0.99998))]
    return [[0x4000 | (0x100 if K["lc"] else 0) | ck(fd)] + fd,
            [0x5000 | k << 9 | (0x100 if d else 0) | ck(md)] + md]


def ref(x, K):
    """Float reference, from the messages' own numbers."""
    m = encode(K)
    klc, klo, glo, khi, ghi = [gen.w2f(w) for w in gen.filt_words(K["lc"], K["low"], K["high"])]
    klc /= 32
    h = m[1]
    k = (h[0] >> 9) & 7; drv = h[0] & 0x100
    G = h[1] / 65536 * 2 ** k; ig = h[2] / 65536
    b = ((h[3] ^ 0x8000) - 0x8000) / 32768; sb = ((h[4] ^ 0x8000) - 0x8000) / 32768
    og4 = h[5] / 65536; c = h[6] / 65536; kn = h[7] / 65536; q4 = h[8] / 65536; saf = h[6] != 0
    R = gen.w2f(gen.R_DC)
    y = np.zeros_like(x); clips = 0
    for ch in range(2):
        s1 = s2 = sl = sh = 0.0; dx = dy = 0.0
        for n in range(len(x)):
            v = max(-1.0, min(1 - 2 ** -23, x[n, ch])) / 4
            if K["lc"]:
                s1 += klc * (v - s1); v = v - s1
                s2 += klc * (v - s2); v = v - s2
            sl += klo * (v - sl); v = v + 4 * glo * sl
            sh += khi * (v - sh); v = v + 4 * ghi * (v - sh)
            if drv:
                z = max(-1.0, min(1.0, G * v + b))
                t = (z - z ** 3 / 3 - sb) * ig
                o = t - dx + R * dy; dx, dy = t, o; v = o
            v = v * og4 * 16
            if saf and abs(v) > kn:
                clips += 1
                t = abs(v) - kn
                mag = c if t >= 2 * (c - kn) else kn + t - t * t * q4 * 4
                v = math.copysign(mag, v)
            y[n, ch] = max(-1.0, min(1 - 2 ** -23, v))
    return y, clips


def run(x, K):
    n = len(x) // 16
    xi = np.zeros(((n + PRE) * 16, 2)); xi[PRE * 16:] = x[:n * 16]
    ints = np.clip(np.round(xi * 2 ** 23), -2 ** 23, 2 ** 23 - 1).astype(np.int64) << 8
    (HERE / "in.raw").write_bytes(ints.astype(np.int32).tobytes())
    m = encode(K)
    (HERE / "msg.raw").write_bytes(b"".join(struct.pack("<9H", *m[f % 2]) for f in range(n + PRE)))
    r = subprocess.run([str(HOST), str(HERE / "mk.bin"), "%x" % ORG, str(HERE / "pt.bin"), "%x" % PTAB,
                        str(HERE / "in.raw"), str(HERE / "msg.raw"), str(HERE / "out.raw")], capture_output=True, text=True)
    if r.returncode:
        print(r.stderr); sys.exit(1)
    o = np.frombuffer((HERE / "out.raw").read_bytes(), dtype=np.int32).reshape(-1, 2) / 2 ** 31
    return o[PRE * 16:], r.stderr.strip().splitlines()[-1]


def db(v): return 20 * math.log10(max(v, 1e-12))


def main():
    build()
    t = np.arange(44100 // 4) / 44100.0
    rng = np.random.default_rng(1)
    mix = (0.25 * np.sin(2 * math.pi * 55 * t) + 0.15 * np.sin(2 * math.pi * 440 * t)
           + 0.05 * rng.standard_normal(len(t)) + 0.1 * np.sin(2 * math.pi * 9000 * t))
    x = np.stack([mix, np.roll(mix, 37) * 0.9], 1)
    hot = x * 3.5
    cases = [("flat", x, {}), ("low cut 80 Hz", x, dict(lc=60)), ("low cut 300 Hz", x, dict(lc=127)),
             ("low +12", x, dict(low=124)), ("low -12", x, dict(low=4)), ("high +12", x, dict(high=124)),
             ("high -6", x, dict(high=34)), ("drive 40", x, dict(drive=40)), ("drive 127", x, dict(drive=127)),
             ("gain +12", x, dict(gain=124, safety=0)), ("gain -12", x, dict(gain=4)),
             ("hot into safety -1", hot, {}), ("hot, safety -6", hot, dict(safety=61)),
             ("low cut 20 Hz", x, dict(lc=1)), ("low cut 20, low -12", x, dict(lc=1, low=4)),
             ("everything", hot, dict(lc=40, low=94, high=80, drive=90, gain=74, safety=118))]
    worst = -999
    for name, sig, k in cases:
        K = knobs_of(**k)
        o, cnt = run(sig, K)
        r, clips = ref(sig[:len(o)], K)
        e = np.sqrt(np.mean((o - r) ** 2)); s = np.sqrt(np.mean(r ** 2))
        gin = db(np.sqrt(np.mean(sig[:len(o)] ** 2))); gout = db(s)
        worst = max(worst, db(e / s))
        print(f"{name:22s} err {db(e / s):7.1f} dB  in {gin:6.1f} out {gout:6.1f} dBFS  peak {db(np.max(np.abs(o))):6.2f}  clips {clips:5d}  {cnt}")
    print("worst", round(worst, 1), "dB")


if __name__ == "__main__":
    main()
