"""SUPERSAW's integer model: what ssaw.asm computes, word for word (prototype v0, 4 Dec 2026; code written by Claude).

control(): the ColdFire's side in this prototype, in floats (Adam Szabo's curves, "How to Emulate the Super Saw",
KTH 2010; the high-pass is a 2-pole at the lowest note, Q 0.9) -> the record's integers.
Voice.frame(): the DSP's side, 56-bit accumulators as the chip has them.
"""
import math
import gen_ssaw as G

SR = 44100
OFFS_SIDE = [-0.11002313, -0.06288439, -0.01952356, 0.01991221, 0.06216538, 0.10745242]
POLY = [10028.7312891634, -50818.8652045924, 111363.4808729368, -138150.6761080548, 106649.6679158292,
        -53046.9642751875, 17019.9518580080, -3425.0836591318, 404.2703938388, -24.1878824391, 0.6717417634,
        0.0030115596]
M24, M56 = (1 << 24) - 1, (1 << 56) - 1
LEVEL = 0.75        # seven saws in phase (DETN 0, or the first moments after power-on) through the high-pass peak near 1.3 x their sum

def s24(v): v &= M24; return v - (1 << 24) if v & 0x800000 else v
def s56(v): v &= M56; return v - (1 << 56) if v >> 55 else v
def a1(acc): return (acc >> 24) & M24
def lim(acc):
    """a move from the whole accumulator: limited to 24 bits"""
    return 0x7FFFFF if acc >= 1 << 47 else 0x800000 if acc < -(1 << 47) else a1(acc)

def detune_table():
    """the DETN knob's 128 values: Szabo's polynomial, 0 at 0, never falling"""
    t, m = [], 0.0
    for i in range(128):
        x = i / 127.0; y = 0.0
        for c in POLY: y = y * x + c
        y = 0.0 if i == 0 else min(1.0, max(m, y)); m = y; t.append(y)
    t[127] = 1.0
    return t
DET = detune_table()

def hz(note): return 440.0 * 2 ** ((note - 69) / 12.0)

def control(notes, detn, mix, new=0, q=0.9):
    """notes: 1..3 MIDI notes; detn, mix: knobs 0..127 -> the record's 84 halves"""
    n = len(notes); assert 1 <= n <= 3
    d = DET[detn]; x = mix / 127.0
    gc = -0.55366 * x + 0.99785; gs = -0.73764 * x * x + 1.2841 * x + 0.044372
    w = [0] * G.WORDS
    w[0], w[1], w[2], w[G.W_N] = G.SIG0, new, G.SIG1, n
    w[G.W_GC] = min(32767, int(round(gc * LEVEL / n * 32768))); w[G.W_GS] = min(32767, int(round(gs * LEVEL / n * 32768)))
    om = 2 * math.pi * hz(min(notes)) / SR
    al = math.sin(om) / (2 * q); c = math.cos(om)
    for pos, v in ((G.W_B0, (1 + c) / 2 / (1 + al)), (G.W_A1, 2 * c / (1 + al)), (G.W_A2, -(1 - al) / (1 + al))):
        iv = max(-(1 << 23), min((1 << 23) - 1, int(round(v * (1 << 22))))) & M24
        w[pos], w[pos + 1] = iv >> 16, iv & 0xFFFF
    for k in range(21):
        note, j = divmod(k, 7)
        if note < n:
            f = hz(notes[note]) * (1 + d * OFFS_SIDE[j] if j < 6 else 1.0)
            iv = int(round(f / SR * (1 << 24))) & M24
        else: iv = 0
        w[G.W_INC + 2 * k], w[G.W_INC + 2 * k + 1] = iv >> 16, iv & 0xFFFF
    return w

class Voice:
    def __init__(self): self.m = [0] * 64
    def frame(self, w):
        """one frame's 16 output words (24 bits), or 16 zeros for a record the DSP refuses; None: not ours"""
        if (w[0] & 0xFFFF) != G.SIG0 or (w[2] & 0xFFFF) != G.SIG1: return None
        n = w[G.W_N] & 0xFFFF
        if not 1 <= n <= 3: return [0] * 16
        m = self.m; m[G.NN] = n
        if w[1] & 1: m[G.X1] = m[G.X2] = m[G.Y1] = m[G.Y2] = 0
        m[G.GC] = w[G.W_GC] & 0xFFFF; m[G.GS] = w[G.W_GS] & 0xFFFF
        for pos, dst in ((G.W_B0, G.B0), (G.W_A1, G.A1), (G.W_A2, G.A2)):
            m[dst] = (((w[pos] & 0xFF) << 16) + (w[pos + 1] & 0xFFFF)) & M24
        for k in range(21):
            m[G.INC + k] = (((w[G.W_INC + 2 * k] & 0xFF) << 16) + (w[G.W_INC + 2 * k + 1] & 0xFFFF)) & M24
        out = []
        for _ in range(16):
            b = 0
            for note in range(n):
                for j in range(7):
                    k = 7 * note + j
                    a = s56((s24(m[G.PH + k]) << 24) + (s24(m[G.INC + k]) << 24))
                    x1 = a1(a); m[G.PH + k] = x1
                    if j < 6: b = s56(b + (s24(x1) << 24))
                    else:
                        a = (s24(x1) << 24) >> 2
                        if note == 0: m[G.TC] = a1(a)
                        else:
                            x1 = a1(a); a = s56((s24(m[G.TC]) << 24) + (s24(x1) << 24)); m[G.TC] = a1(a)
            b >>= 5; y0 = a1(b); b = s56((s24(y0) * s24(m[G.GS]) * 2) << 10)
            a = (s24(m[G.TC]) << 24) >> 1; y0 = a1(a); a = s56((s24(y0) * s24(m[G.GC]) * 2) << 8); a = s56(a + b)
            x1 = a1(a); a = s24(x1) << 24
            a = s56(a - 2 * (s24(m[G.X1]) << 24) + (s24(m[G.X2]) << 24)); a >>= 2; y0 = a1(a)
            a = s56((s24(y0) * s24(m[G.B0]) * 2) << 2)
            a = s56(a + s24(m[G.Y1]) * s24(m[G.A1]) * 2); a = s56(a + s24(m[G.Y2]) * s24(m[G.A2]) * 2)
            a = s56(a << 1)
            m[G.X2] = m[G.X1]; m[G.X1] = x1; m[G.Y2] = m[G.Y1]; m[G.Y1] = lim(a)
            out.append(lim(a))
        return out
