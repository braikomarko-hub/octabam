"""SAWWW's ColdFire unit (modules/sawww/sawww.s, the source text) in cfsim, on OCTA303's mock of OS 1.40C
(tools/octa303/sim/harness.py): sw_render's record for the DSP, word for word, and what it leaves to stock.
usage (repo root): python3 tools/supersaw/test_sawww_cf.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
os.environ['OCTA_SRC'] = os.path.join(ROOT, 'modules', 'sawww', 'sawww.s')
sys.path.insert(0, os.path.join(ROOT, 'tools', 'octa303', 'sim')); sys.path.insert(0, os.path.join(ROOT, 'tools', 'octa303')); sys.path.insert(0, HERE)
import harness as H
import gen_ssaw as G, ssaw_int as S

SLOT = lambda track, ping: 0x80001c90 + (ping & 1) * 0xa80 + 336 * track
SENT = 0x7E57

class Rig(H.Rig):
    def sign(self, track, on=True, part=0):
        m = self.cpu.mem; P = H.BANK + H.PART_OFF + part * 6322
        m.w(H.BANKP, 'l', H.BANK); m.w(H.PARTB, 'b', part); m.w(P + 0x22 + track, 'b', 1)
        for i, b in enumerate(b'SW\x01' if on else b'\0\0\0'): m.w(P + 0x3c + 30 * track + i, 'b', b)
    def render(self, track, words, start, end, startbit, ping=0, feed=None):
        """one call; returns (the record's eight halves or None when the slot is untouched, stock's view)"""
        m = self.cpu.mem
        if start == 0:
            for i in range(8): m.w(SLOT(track, ping) + 2 * i, 'w', SENT)
        for i, w in enumerate(words): m.w(H.FRAME + 2 * i, 'w', w)
        m.w(H.NIBBLE + track, 'b', 0x10 if startbit else 0)
        m.w(H.CUR, 'l', 0xABCDEF00); m.w(H.CURSOR, 'l', H.CUR)
        self.feed = feed or H.SILENCE
        self.cpu.a[7] = H.STACK
        for v in reversed([track, 0x800000e4 + ping, start, end]): self.cpu.a[7] -= 4; m.w(self.cpu.a[7], 'l', v)
        sp0 = self.cpu.a[7]; n_seen = len(self.seen)
        for r in range(8): self.cpu.d[r] = 0x11110000 + r
        for r in range(7): self.cpu.a[r] = 0x22220000 + r
        self.cpu.call('sw_render')
        assert self.cpu.a[7] == sp0, 'stack not balanced'
        for r in range(2, 8): assert self.cpu.d[r] == 0x11110000 + r, 'd%d not preserved' % r
        for r in range(2, 7): assert self.cpu.a[r] == 0x22220000 + r, 'a%d not preserved' % r
        assert len(self.seen) == n_seen + 1, 'the stock renderer runs once a call'
        assert self.cpu.d[0] == 0xC0DE0000 + track, 'stock return value not handed back'
        assert [m.r(H.FRAME + 2 * i, 'w') for i in range(6)] == list(words), 'the frame words come back as they were'
        rec = [m.r(SLOT(track, ping) + 2 * i, 'w') for i in range(8)]
        self.shipped = [m.r(H.CUR + 16 + 4 * i, 'l') for i in range(2 * (end - start))]
        return (None if rec == [SENT] * 8 else rec), self.seen[-1]

def tune(raw, frac=0): return (raw << 8 | frac) & 0xFFFF
def expect(words, new):
    p = max(-9216, min(9216, words[0] - 0x4000))
    return [G.SIG0, new, G.SIG1, max(0, min(0x7FFF, 48 * 256 + p))] + list(words[1:5])

fails = []
def check(name, cond, detail=''):
    print(('PASS  ' if cond else 'FAIL  ') + name + (('   ' + str(detail)) if detail and not cond else ''))
    if not cond: fails.append(name)

r = Rig()
W = [tune(64), 50 << 8, 100 << 8, 3 << 8, 64 << 8, 0]
# 1. a FLEX track that is not signed: stock's, untouched
rec, (args, seen) = r.render(2, W, 0, 16, True)
check('unsigned_track_is_stocks', rec is None and seen == W, (rec, seen))
# 2. a signed track's START: latched, the stock call neutral, the first record
r.sign(1)
rec, (args, seen) = r.render(1, W, 0, 16, True)
check('start_record', rec == expect(W, 1), (rec, expect(W, 1)))
check('start_stock_call_is_neutral', seen[0] == 0x4000 and seen[3] == 0x7f00 and seen[1] == W[1], seen)
check('tune_64_is_c3', rec is not None and rec[3] == 48 << 8)
# 3. the next frame in two calls: nothing after the first, the record after the last, w1 clear
W2 = [tune(67, 0x80), 51 << 8 | 0x12, 99 << 8, 4 << 8, 70 << 8, 0x1234]
rec, _ = r.render(1, W2, 0, 5, False)
check('first_call_of_two_writes_no_record', rec is None, rec)
rec, _ = r.render(1, W2, 5, 16, False)
check('second_call_writes_the_record', rec == expect(W2, 0), (rec, expect(W2, 0)))
check('tune_fraction_and_lfo_bits_kept', rec is not None and rec[3] == (51 << 8 | 0x80) and rec[4] == W2[1])
# 4. TUNE's ends: the word clamps at +-36 semitones
for raw in (0, 20, 28, 100, 127):
    Wc = [tune(raw)] + W[1:]
    rec, _ = r.render(1, Wc, 0, 16, False)
    check('tune_clamp_raw_%d' % raw, rec == expect(Wc, 0) and 12 << 8 <= rec[3] <= 84 << 8, rec)
# 5. the other ping's slot
rec, _ = r.render(1, W, 0, 16, False, ping=1)
check('ping_1_slot', rec == expect(W, 0), rec)
# 6. the DSP's model takes the record: a C3 major chord's three notes
V = S.Voice(); out = V.frame(rec + [0] * (G.WORDS - 8))
check('dsp_model_reads_the_record', out is not None and V.m[G.NN] == 3 and V.m[G.INC] == G.TABLE[G.OFF['INC'] + 48]
      and V.m[G.INC + 1] == G.TABLE[G.OFF['INC'] + 52] and V.m[G.INC + 2] == G.TABLE[G.OFF['INC'] + 55])
# 7. a START after the signature has gone: stock's again
r.sign(1, on=False)
rec, (args, seen) = r.render(1, W, 0, 16, True)
check('unsigned_at_a_start_goes_back_to_stock', rec is None and seen == W, (rec, seen))
# 8. signed again: the first record clears the high-pass state again
r.sign(1)
rec, _ = r.render(1, W, 0, 16, True)
check('signed_again_first_record', rec == expect(W, 1), rec)
# 9. a second signed track; a third is past the limit of two machines a Part and stays stock's
r.sign(3); rec, _ = r.render(3, W, 0, 16, True)
check('second_machine_track', rec == expect(W, 1), rec)
r.sign(5); rec, (args, seen) = r.render(5, W, 0, 16, True)
check('third_machine_track_is_past_the_limit', rec is None and seen == W, (rec, seen))
# 10. STOP: the transport's running -> stopped edge unlatches the track; the next START latches it again
TRANSPORT, KILLMASK = 0x800065b8, 0x8000184b
m = r.cpu.mem
m.w(TRANSPORT, 'l', 1)
rec, _ = r.render(1, W, 0, 16, True)
check('start_while_running', rec == expect(W, 0) or rec == expect(W, 1), rec)
rec, _ = r.render(1, W, 0, 16, False)
check('running_frame', rec == expect(W, 0), rec)
LOUD = lambda i: 0x12340000 + i
rec, _ = r.render(1, W, 0, 16, False, feed=LOUD)
check('a_live_track_leaves_the_shipped_samples', rec == expect(W, 0) and r.shipped[0] == LOUD(0))
m.w(TRANSPORT, 'l', 0)
rec, (args, seen) = r.render(1, W, 0, 16, False, feed=LOUD)
check('stop_ends_the_note', rec is None and seen[0] == 0x4000 and not any(r.shipped), (rec, seen, r.shipped[:4]))
rec, (args, seen) = r.render(1, W, 0, 7, False, feed=LOUD); z1 = not any(r.shipped)
rec2, _ = r.render(1, W, 7, 16, False, feed=LOUD)
check('dead_track_is_silent_on_both_calls', rec is None and rec2 is None and z1 and not any(r.shipped) and seen[0] == 0x4000, (rec, rec2))
rec, _ = r.render(1, W, 0, 16, True)                       # a trig key while stopped
check('note_played_while_stopped', rec == expect(W, 1), rec)
rec, _ = r.render(1, W, 0, 16, False)
check('it_keeps_sounding_while_stopped', rec == expect(W, 0), rec)
m.w(KILLMASK, 'b', 0xFF)                                   # STOP STOP
rec, _ = r.render(1, W, 0, 16, False)
check('stop_stop_ends_it', rec is None, rec)
rec, _ = r.render(1, W, 0, 16, True)                       # a trig whose kill bit stock has not cleared yet
check('a_start_is_not_killed_on_its_own_frame', rec == expect(W, 1), rec)
rec, _ = r.render(1, W, 0, 16, False)
check('and_the_set_bit_ends_it_next_frame', rec is None, rec)
m.w(KILLMASK, 'b', 0xFF & ~(1 << 1))                       # the track's next trig clears its bit
rec, _ = r.render(1, W, 0, 16, True)
check('next_trig_after_stop_stop', rec == expect(W, 1), rec)
m.w(TRANSPORT, 'l', 1); m.w(KILLMASK, 'b', 0)              # PLAY: a stale S_RUN must not end the first note
rec, _ = r.render(1, W, 0, 16, True); rec2, _ = r.render(1, W, 0, 16, False)
check('play_after_stop', rec is not None and rec2 == expect(W, 0), (rec, rec2))
# 11. the signature goes without a trig (another Part, the machine list): stock's at once, its own knobs
rec, _ = r.render(3, W, 0, 16, True); rec2, _ = r.render(3, W, 0, 16, False)
check('track_3_live', rec2 == expect(W, 0), rec2)
r.sign(3, on=False)
rec, (args, seen) = r.render(3, W, 0, 16, False, feed=LOUD)
check('signature_gone_without_a_trig', rec is None and seen == W and r.shipped[0] == LOUD(0), (rec, seen))
# 12. LFO SETUP's destination names (sw_lfo_name at 0x4003bff0): a signed track gets the machine's record,
#     with TUNE DETN MIX CHRD HPF, the sixth knob and SETUP's six switched off; every other track stock's
def lfoname(signed, machine=1):
    rig = Rig(); c = rig.cpu; mm = c.mem
    for i in range(0x192): mm.w(FLEX_P + i, 'b', (i * 7 + 3) & 0xFF)
    part, track = 2, 5; P = H.BANK + H.PART_OFF + part * 6322; mm.w(P + 0x22 + track, 'b', machine)
    for i, x in enumerate(b'SW\x01' if signed else b'\0\0\0'): mm.w(P + 0x3c + 30 * track + i, 'b', x)
    c.a[0] = P + 0x22 + track; c.d[1] = track; c.d[2] = 4; c.a[2] = 0x6602; c.a[4] = 0x6604
    c.a[7] = H.STACK; out = []
    c.hooks[0x4003c058] = lambda cpu: out.append(('rec', cpu.a[2]))
    c.hooks[0x4003c054] = lambda cpu: out.append(('stock', cpu.a[0], cpu.d[0]))
    c.call('sw_lfo_name')
    kept = c.d[1] == track and c.d[2] == 4 and c.a[4] == 0x6604 and c.a[7] == H.STACK
    return (out[0] if out else None), kept, rig
FLEX_P, PB_TABLE = 0x400d31ae, 0x400d5f38                # sawww.s FLEX_P, PB_TABLE
_r, _k, _rig = lfoname(True)
_rec = _r[1] if _r and _r[0] == 'rec' else 0
_txt = lambda a, n: bytes(_rig.cpu.mem.r(a + i, 'b') for i in range(n))
check('lfo_names_machine_record', _k and _rec and [_txt(_rec + 0x16 + 6 * i, 4).rstrip(b'\0') for i in range(5)]
      == [b'TUNE', b'DETN', b'MIX', b'CHRD', b'HPF'], (_r, _k))
check('unused_knobs_switched_off', _rec and _rig.cpu.mem.r(_rec + 0x18a, 'l') == 0
      and _rig.cpu.mem.r(_rec + 0x18e, 'l') == 0x00011111, _rec and hex(_rig.cpu.mem.r(_rec + 0x18e, 'l')))
check('lfo_names_flex_and_others_stock', lfoname(False)[:2] == (('stock', PB_TABLE, 1), True)
      and lfoname(False, machine=2)[:2] == (('stock', PB_TABLE, 2), True), (lfoname(False)[:2], lfoname(False, 2)[:2]))
print('test_sawww_cf: %s' % ('OK' if not fails else 'FAILED ' + ', '.join(fails)))
sys.exit(1 if fails else 0)
