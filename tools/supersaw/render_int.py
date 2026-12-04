"""render the integer model (what the DSP computes) to a wav, and measure it against the same voice in floats"""
import math, struct, sys, wave
import ssaw_int as S, gen_ssaw as G

def render(events, dur, detn, mix):
    """events: (t, [notes]); returns the DSP's words as floats and the float twin's samples"""
    V = S.Voice(); out = []; ref = []
    nfr = int(dur * S.SR / 16); ei = -1
    ph = [0.0] * 21; fx1 = fx2 = fy1 = fy2 = 0.0
    for f in range(nfr):
        t = f * 16 / S.SR; new = 0
        while ei + 1 < len(events) and events[ei + 1][0] <= t: ei += 1
        notes = events[ei][1]
        w = S.control(notes, detn, mix)
        out += [S.s24(v) / 8388608.0 for v in V.frame(w)]
        # the float twin: the same steps, gains and coefficients before rounding
        n = len(notes); d = S.DET[detn]; x = mix / 127.0
        gc = (-0.55366 * x + 0.99785) * S.LEVEL / n; gs = (-0.73764 * x * x + 1.2841 * x + 0.044372) * S.LEVEL / n
        om = 2 * math.pi * S.hz(min(notes)) / S.SR; al = math.sin(om) / 1.8; c = math.cos(om)
        b0 = (1 + c) / 2 / (1 + al); a1 = -2 * c / (1 + al); a2 = (1 - al) / (1 + al)
        ks = list(range(n)) + list(range(3, 3 + 6 * n))
        inc = {k: (((w[G.W_DEC + 2 * k] & 0xFF) << 16) + w[G.W_DEC + 2 * k + 1]) / 16777216.0 for k in ks}   # the DSP's own steps: no drift between the two
        for _ in range(16):
            sc = ss = 0.0
            for k in ks:
                ph[k] += inc[k]; ph[k] -= math.floor(ph[k] + 0.5)       # -0.5..0.5, as the signed word
                if k >= 3: ss += 2 * ph[k]
                else: sc += 2 * ph[k]
            xin = (sc * gc + ss * gs) / 8
            y = b0 * (xin - 2 * fx1 + fx2) - a1 * fy1 - a2 * fy2
            fx2, fx1, fy2, fy1 = fx1, xin, fy1, y
            ref.append(y)
    return out, ref

def snr(a, b):
    s = sum(v * v for v in b); n = sum((u - v) ** 2 for u, v in zip(a, b))
    return 10 * math.log10(s / n) if n else 999.0

def save(name, x, gain):
    with wave.open(name, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(S.SR)
        w.writeframes(b''.join(struct.pack('<h', max(-32767, min(32767, int(v * gain * 32767)))) for v in x))

if __name__ == '__main__':
    o = sys.argv[1]
    cases = [('7_DSP_nota_bassa_La0', [(0, [21])], 3.0, 50, 100),
             ('8_DSP_nota_La2', [(0, [45])], 3.0, 64, 110),
             ('9_DSP_accordi_21_seghe', [(0, [45, 48, 52]), (2.5, [41, 45, 48]), (5, [48, 52, 55]), (7.5, [43, 47, 50])], 10.0, 64, 127)]
    for name, ev, dur, detn, mix in cases:
        a, b = render(ev, dur, detn, mix)
        pk = max(abs(v) for v in a)
        print('%s: peak %.3f of full scale (%.1f dBFS), DSP against the float twin: %.1f dB' % (name, pk, 20 * math.log10(pk), snr(a, b)))
        save('%s/%s.wav' % (o, name), a, 0.89 / pk)
