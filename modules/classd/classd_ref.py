"""CLASS D references.

1. `ClassD` -- the idea in floating point: a triangle carrier, two
   comparators that return the part of the sample the driven input spends
   above the triangle and above its mirror image, their half sum (a
   three-level pulse train, silent on silence) plus OSC times their half
   difference (the idle square), the VCA, a one-pole filter. What the module is measured against.
2. `fixed()` -- classd.asm, instruction for instruction, in integers
   (DISTORX's primitives: modules/distorx/distorx_ref.py). The gate requires
   the assembled code to match it bit for bit.
"""
import importlib.util
import math
import pathlib
import sys

import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
import toolpath  # noqa: E402,F401

_spec = importlib.util.spec_from_file_location("classd_manifest", HERE / "manifest.py")
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)
_spec = importlib.util.spec_from_file_location("superod_ref_prims", HERE.parent / "distorx/distorx_ref.py")
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)
FS = M.FS
s24, lim, a1, a0, acc, mpy, and_imm, add_imm, asl, div24 = (
    P.s24, P.lim, P.a1, P.a0, P.acc, P.mpy, P.and_imm, P.add_imm, P.asl, P.div24)
C = {k: s24(v) for k, v in M.CONSTQ.items()}
DEFAULTS = {"LEVL": 127, "DRIV": 0, "FREQ": 127, "TONE": 127, "OSC": 0, "MIX": 127}
SLOTS = ("LEVL", "DRIV", "FREQ", "TONE", "OSC", "MIX")


def note_hz(n):
    return M.F0 * 2.0 ** (n / 12)


# =============================================================================
# 1. the idea, float
# =============================================================================
class ClassD:
    def __init__(self, fs=FS, LEVL=127, DRIV=0, FREQ=127, TONE=127, OSC=0, MIX=127, inc=None):
        self.inc = 2.0 * note_hz(FREQ) / fs if inc is None else inc   # inc: the module's own step, to stay in phase with it
        self.K = min(1.0 / self.inc, M.KCAP)
        self.hf = FREQ >= 127                 # the carrier out of hearing: the modulator gives back its input
        self.drv = 1.0 + (M.DRIVE_MAX - 1) * (DRIV / 128.0) ** 2
        self.lev = LEVL / 127.0
        self.osc = OSC / 127.0
        self.g = M.TONE_G0 + M.TONE_G1 * (TONE / 128.0) ** 2
        self.mix = MIX / 127.0
        self.ph = 0.0
        self.s = [0.0, 0.0]

    def run(self, L, R):
        L = np.asarray(L, float); R = np.asarray(R, float)
        out = [np.empty_like(L), np.empty_like(R)]
        clip = lambda v: max(-1.0, min(1.0, v))
        for n in range(len(L)):
            self.ph += self.inc
            if self.ph >= 1.0:
                self.ph -= 2.0
            tri = 2.0 * abs(self.ph) - 1.0
            for ch, x in enumerate((L[n], R[n])):
                xd = clip(x * self.drv)
                c1 = clip(self.K * (xd - tri))
                c2 = clip(self.K * (xd + tri))
                wet = self.lev * (xd if self.hf else (c1 + c2) / 2 + self.osc * (c1 - c2) / 2)
                self.s[ch] += self.g * (wet - self.s[ch])
                out[ch][n] = x + self.mix * (self.s[ch] - x)
        return out[0], out[1]


# =============================================================================
# 2. the module, bit for bit
# =============================================================================
def page_words(LEVL=127, DRIV=0, FREQ=127, TONE=127, OSC=0, MIX=127, frac=0):
    """The page words dsp_host / the frame builder write for these knobs."""
    kn = {k: 0 for k in range(16)}
    for slot, v in enumerate((LEVL, DRIV, FREQ, TONE, OSC, MIX)):
        kn[slot] = ((v & 0x7F) << 16) | ((frac & 0xFF) << 8)
    return kn


def block(kn):
    """PER BLOCK: the page words -> the r7 slots."""
    w = lambda i: lim(and_imm(acc(kn[i]), 0x7FFFFF))
    stretch = lambda x: lim(acc(x) + mpy(x, C["STRETCH"]))
    st = {}
    st["lev"] = stretch(w(0))
    x0 = lim(mpy(w(1), w(1)))
    st["drv"] = lim(add_imm(mpy(x0, C["D15"]), M.CONSTQ["D1"]))
    n = a1(and_imm(acc(kn[2]), 0x7F0000) >> 16)
    st["hf"] = a1(acc(n) - acc(0x7F)) == 0
    passes = a1(acc(0x80) - acc(n))
    x0 = C["INCTOP"]
    for _ in range(passes):
        x0 = lim(mpy(x0, C["SEMI"]))
    st["inc"] = x0
    y0 = lim(acc(x0) - acc(1))
    A = acc(C["KNUM"])
    if A - acc(x0) >= 0:
        A = acc(y0)
    st["kq"] = s24(div24(A >> 24, x0))
    x0 = lim(mpy(w(3), w(3)))
    st["g"] = lim(add_imm(mpy(x0, C["TG1"]), M.CONSTQ["TG0"]))
    st["osc"] = stretch(w(4))
    st["mix"] = stretch(w(5))
    return st


def fixed(Lq, Rq, kn_words, frames=16, state=None):
    """Bit-exact render. kn_words: dict slot -> page word, or a list of such dicts, one a block.
    state: {"ph", "s"} carried between calls. Returns (L, R, state)."""
    Lq = [int(v) for v in Lq]; Rq = [int(v) for v in Rq]
    n = len(Lq)
    S = state or {"ph": 0, "s": [0, 0]}
    oL, oR = [0] * n, [0] * n
    for b0 in range(0, n, frames):
        kn = kn_words[b0 // frames] if isinstance(kn_words, list) else kn_words
        st = block(kn)
        for i in range(b0, min(b0 + frames, n)):
            A = acc(S["ph"]) + acc(st["inc"])
            S["ph"] = a1(A)
            A = abs(acc(S["ph"]))
            A = add_imm(asl(A, 1), 0x800000)
            th = lim(acc(lim(A)) >> 1)                                # tri/2
            for ch, x in enumerate((Lq[i], Rq[i])):
                xd = lim(asl(mpy(x, st["drv"]), 4))
                c1 = lim(asl(mpy(lim((acc(xd) >> 1) - acc(th)), st["kq"]), 7))
                c2n = lim(asl(mpy(lim(-((acc(xd) >> 1) + acc(th))), st["kq"]), 7))      # -c2
                B = (acc(c1) + acc(c2n)) >> 1
                A = ((acc(c1) - acc(c2n)) >> 1) + mpy(lim(B), st["osc"])
                if st["hf"]:
                    A = acc(xd)
                wet = lim(mpy(lim(A), st["lev"]))
                s = S["s"][ch]
                A = (acc(wet) - acc(s)) >> 1
                A = asl(mpy(lim(A), st["g"]), 1) + acc(s)
                s = lim(A)
                S["s"][ch] = s
                A = (acc(s) - acc(x)) >> 1
                A = asl(mpy(lim(A), st["mix"]), 1) + acc(x)
                (oL if ch == 0 else oR)[i] = lim(A)
    return oL, oR, S
