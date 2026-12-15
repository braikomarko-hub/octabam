"""The window form of the hybrid (octa303.s built with O3_SEAM = 1 and O3_WIN = 1; docs IBRIDA_FINESTRA, step 3) in
cfsim, against hyb.Voice(win=True), frame by frame: the record halfword for halfword, the header's samples.

Each frame the test sets what octa303.s reads from outside:
  dl_o3_live  DLPUMP keeps the hybrid's code loaded (set when it arms the load, cleared before the withdrawal)
  lm_dsp+44   LOAD METER's record byte 15: the low byte of the DSP's BOUND word ($ed while the code is bound)
  lm_dsp+8/12, +16/20  core 0's and core 1's busy and period (timer counts), for the room test
and, for the room test, H_MODE of the other tracks of the core (another hybrid voice on the same DSP).

Checks: the model and the ColdFire code agree on every frame; the voice goes to the DSP only at a quiet start (a
note on a silent voice), leaves it at once when the code goes, never writes a record (or a sleep record) for a voice
the DSP does not have; with the code there from the start it is the v10 hybrid record for record; never there, the
ColdFire-only voice (v11) sample for sample.
usage (worktree root): python3 tools/octa303/seam/test_win_cf.py [frames]"""
import os, random, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..', 'sim'))
import harness as H
import hyb
R, T = hyb.R, hyb.T
FRAMES = int(sys.argv[1]) if len(sys.argv) > 1 else 400
REC = 0x80001c90
LIVE, LMD = 0x5E000000, 0x5E000100            # the two outside words' addresses in cfsim (defsyms)
H_MODE, H_WQ = 228, 236
LIMITS = dict(H.O3W_LIMITS)
fails = []

def check(name, ok, detail=''):
    print('%-4s %s %s' % ('ok' if ok else 'FAIL', name, detail))
    if not ok: fails.append(name)

def W(tune=0, cut=64, res=64, env=64, dec=64, acc=0):
    return [0x4000 + tune * 256, cut << 8, res << 8, env << 8, dec << 8, acc << 8]

def ctx(live=1, rb=0xED, busy=(9000, 9000), period=(36256, 36256), others=()):
    """the outside words for one frame: busy/period = (core 0, core 1); others = tracks whose H_MODE is 1"""
    return dict(live=live, rb=rb, busy=busy, period=period, others=tuple(others))

def room(c, track):
    core = 1 if track < 4 else 0                   # tracks 0-3: core 1 (payload B), 4-7: core 0 (payload A)
    n = sum(1 for t in c['others'] if t != track and (t < 4) == (track < 4))
    mx = LIMITS['O3W_MAXB'] if core == 1 else LIMITS['O3W_MAXA']
    lim = LIMITS['O3W_LIMB'] if core == 1 else LIMITS['O3W_LIMA']
    p = c['period'][core]
    return n < mx and p > 0 and c['busy'][core] * 100 < p * lim

def run(script, ctxs, track=0, win=True, split=None):
    """script: frames (words, start_at or None, code, df, setup); ctxs: one ctx() a frame (win only).
    Returns (samples, records, entries, exits, first problem or None, the records)."""
    rig = H.Rig(H.source(True, True, win), defsyms={'dl_o3_live': LIVE, 'lm_dsp': LMD})
    mv = hyb.Voice(win=win); m = rig.cpu.mem; hy0 = rig.cpu.consts['o3_hyb']
    run.rig = rig; nrec = n = ent = ext = 0; nib = 0; recs = []; prev = 0
    for f, (w, start_at, code, df, su) in enumerate(script):
        c = ctxs[f] if win else ctx()
        m.w(LIVE, 'l', c['live']); m.w(LMD + 44, 'l', c['rb'])
        for core in (0, 1):
            m.w(LMD + 8 + 8 * core, 'l', c['busy'][core]); m.w(LMD + 12 + 8 * core, 'l', c['period'][core])
        for t in range(8):
            if t != track: m.w(hy0 + 256 * t + H_MODE, 'l', 1 if t in c['others'] else 0)
        mv.allowed = bool(c['live']) and c['rb'] == 0xED; mv.room = room(c, track)
        rig.path(3, '/AUDIO/ACID/X.WAV'); rig.voice(track, True, 3); rig.machine(track, su, sign=True)
        if start_at is not None: nib = start_at
        calls = [(0, 16)] if not nib else [(0, nib), (nib, 16)]
        if split and start_at is None: calls = [(0, split), (split, 16)]
        cf = []; mod = []
        m.w(REC + 336 * track, 'w', 0)
        for (a, b) in calls:
            last = b == 16; stb = start_at is not None
            L, Rr = rig.call(track, w, a, b, stb, H.SILENCE, df, 1)
            cc = min(su[0], 7) if (last and stb) else -1
            r = mv.call(w, last and stb, cc, b - a, df, su, last=last, frame_start=(a == 0), fstart=stb)
            mod += [0] * (b - a) if r is None else r
            cf += L
        want = mv.frame_end()
        words = [m.r(REC + 336 * track + 2 * i, 'w') for i in range(84)]
        hm = m.r(hy0 + 256 * track + H_MODE, 'l')
        if hm != mv.hmode: return n, nrec, ent, ext, 'frame %d: H_MODE %d, model %d' % (f, hm, mv.hmode), recs
        if hm and not prev: ent += 1
        if prev and not hm: ext += 1
        prev = hm
        if words[0] == hyb.SIG0:
            nrec += 1; recs.append(words)
            if want is None: return n, nrec, ent, ext, 'frame %d: a record the model did not write' % f, recs
            live = list(range(4 + hyb.PIECE * (want[3] >> 8))) + list(range(hyb.W_U + 2 * (want[3] & 0xFF), hyb.W_U + 32))
            if any(words[k] != want[k] for k in live):
                i = next(k for k in live if words[k] != want[k])
                return n, nrec, ent, ext, 'frame %d: record half %d = %04x, model %04x' % (f, i, words[i], want[i]), recs
        elif want is not None:
            return n, nrec, ent, ext, 'frame %d: no record, the model wrote one' % f, recs
        else:
            recs.append(None)
        if [x & 0xFFFFFFFF for x in cf] != [x & 0xFFFFFFFF for x in mod]:
            k = next(i for i in range(len(cf)) if (cf[i] ^ mod[i]) & 0xFFFFFFFF)
            return n, nrec, ent, ext, 'frame %d: header sample %d = %08x, model %08x' % (f, k, cf[k] & 0xFFFFFFFF, mod[k] & 0xFFFFFFFF), recs
        n += 16
    return n, nrec, ent, ext, None, recs

def notes(seed, frames, gaps=True):
    """notes of every length with silences between them (so the voice sleeps and quiet starts come), starts anywhere"""
    rnd = random.Random(seed); sc = []
    while len(sc) < frames:
        w = W(rnd.randint(-12, 24), rnd.randint(0, 127), rnd.randint(0, 127), rnd.randint(0, 127),
              rnd.choice([0, 0, 40, 127]), rnd.choice([0, 127]))
        su = [rnd.choice([0, 1, 2, 3, 4, 5, 6, 7]), 0, rnd.randint(0, 127), rnd.randint(0, 127),
              rnd.choice([0, 0, 127, rnd.randint(0, 127)]), rnd.randint(0, 127)]
        k = rnd.choice([rnd.randint(20, 300), rnd.randint(1100, 2000)]) if gaps else rnd.randint(5, 60)
        sc.append((w, rnd.choice([0, rnd.randint(1, 15)]), 0, None, su)); sc += [(w, None, 0, None, su)] * (k - 1)
    return sc[:frames]

# 1. the code never there: the ColdFire-only voice, no record ever
sc = notes(1, FRAMES)
n, nr, en, ex, mm, _ = run(sc, [ctx(live=0)] * len(sc))
check('win_never_loaded_coldfire_only', mm is None and nr == 0 and en == 0, '%d samples' % n if mm is None else mm)
n2, nr2, en2, ex2, mm2, _ = run(sc, [ctx(live=1, rb=0)] * len(sc))
check('win_loaded_not_confirmed_coldfire_only', mm2 is None and nr2 == 0, '%d samples' % n2 if mm2 is None else mm2)

# 2. the code there from the start: the v10 hybrid, record for record
sc = notes(2, FRAMES)
n, nr, en, ex, mm, rw = run(sc, [ctx()] * len(sc))
_, _, _, _, mv10, r10 = run(sc, None, win=False)
same = mm is None and mv10 is None and len(rw) == len(r10) and all(
    (a is None) == (b is None) and (a is None or a[:4] == b[:4]) for a, b in zip(rw, r10))
check('win_loaded_from_the_start_is_v10', same and en == 1 and ex == 0,
      '%d samples, %d records, entries %d' % (n, nr, en) if mm is None else mm)

# 3. the code arrives in the middle of a note: the voice stays on the ColdFire (it dies and sleeps there, P11) until
#    a quiet start, the next note: there the DSP takes it, with a new voice's record
_wd, _sd = W(0, 64, 64, 64, 0, 0), [0, 0, 64, 64, 0, 64]
_wn = W(7, 90, 100, 64, 30, 127)
_ddf = [25, 0, 0, 0, 0, 50, 0, 0, 1, 0, 0, 0]          # dEVILish's VDEC short so the note dies (FM and MUFF 0: classic)
sc = [(_wd, 0, 0, _ddf, _sd)] + [(_wd, None, 0, _ddf, _sd)] * 1399 + [(_wn, 5, 0, _ddf, _sd)] + [(_wn, None, 0, _ddf, _sd)] * 99
cx = [ctx(live=0)] * 40 + [ctx()] * (len(sc) - 40)
n, nr, en, ex, mm, rw = run(sc, cx)
first = next((i for i, r in enumerate(rw) if r is not None), None)
slept = run.rig.cpu.mem.r(run.rig.cpu.consts['o3_state'] + 496, 'l')     # S_DORM now (awake: 0)
check('win_loaded_mid_note_waits_for_a_quiet_start', mm is None and first == 1400 and en == 1 and rw[1400][1] & 1 == 1,
      '%d samples, first record at frame %s (a new voice: %s), entries %d' % (n, first, bool(rw[first][1] & 1) if first else '-', en)
      if mm is None else mm)

# 4. the code goes in the middle of a note: the ColdFire at once, its chain from rest; back only at a quiet start
sc = notes(4, FRAMES)
cx = [ctx()] * 150 + [ctx(live=0)] * 150 + [ctx()] * (len(sc) - 300)
n, nr, en, ex, mm, rw = run(sc, cx)
check('win_withdrawn_mid_note_goes_back', mm is None and ex >= 1 and all(r is None for r in rw[150:300]),
      '%d samples, %d records, entries %d, exits %d' % (n, nr, en, ex) if mm is None else mm)
cx = [ctx()] * 150 + [ctx(rb=0)] * 150 + [ctx()] * (len(sc) - 300)          # the DSP stops confirming
n, nr, en, ex, mm, rw = run(sc, cx)
check('win_unconfirmed_mid_note_goes_back', mm is None and ex >= 1 and all(r is None for r in rw[150:300]),
      '%d samples, exits %d' % (n, ex) if mm is None else mm)

# 5. asleep on the DSP when the code goes: no sleep record; the next note on the ColdFire
_w, _su = W(0, 64, 64, 64, 0, 0), [0, 0, 64, 64, 0, 64]
sc = [(_w, 0, 0, None, _su)] + [(_w, None, 0, None, _su)] * 1399 + [(W(7, 90, 100, 64, 30, 127), 5, 0, None, _su)] + \
     [(W(7, 90, 100, 64, 30, 127), None, 0, None, _su)] * 99
cx = [ctx()] * 1200 + [ctx(live=0)] * (len(sc) - 1200)
n, nr, en, ex, mm, rw = run(sc, cx)
check('win_asleep_when_withdrawn_no_sleep_record', mm is None and all(r is None for r in rw[1200:]) and en == 1,
      '%d samples, %d records, entries %d, exits %d' % (n, nr, en, ex) if mm is None else mm)

# 6. room: another hybrid voice on the same DSP, or a busy DSP, keeps the voice on the ColdFire
for nm, t, c in (('another_voice_same_dsp', 0, ctx(others=(2,))), ('another_voice_other_dsp', 0, ctx(others=(5,))),
                 ('core1_busy', 1, ctx(busy=(9000, 23000))), ('core0_busy_track5', 5, ctx(busy=(19000, 9000))),
                 ('no_load_figures_yet', 0, ctx(period=(0, 0))), ('core0_free_track5', 5, ctx(busy=(9000, 30000)))):
    sc = notes(6, 600)
    n, nr, en, ex, mm, rw = run(sc, [c] * len(sc), track=t)
    expect = room(c, t)
    check('win_room_' + nm, mm is None and (en >= 1) == expect,
          '%d samples, %d records (room %s)' % (n, nr, expect) if mm is None else mm)

# 7. everything at random: the code coming and going, the DSP's load moving, frames split anywhere
for seed in range(3):
    rnd = random.Random(100 + seed); sc = notes(200 + seed, FRAMES * 3); cx = []; c = ctx()
    for f in range(len(sc)):
        if rnd.random() < 0.01:
            c = ctx(live=rnd.choice([0, 1, 1, 1]), rb=rnd.choice([0, 0xED, 0xED, 0xED]),
                    busy=(rnd.randint(5000, 25000), rnd.randint(5000, 30000)), others=rnd.choice([(), (), (1,), (6,)]))
        cx.append(c)
    n, nr, en, ex, mm, rw = run(sc, cx, track=rnd.choice([0, 3, 4, 7]), split=rnd.choice([None, None, 5, 11]))
    check('win_random_%d' % seed, mm is None, '%d samples, %d records, entries %d, exits %d' % (n, nr, en, ex) if mm is None else mm)

print('test_win_cf: %s' % ('OK' if not fails else '%d FAILED' % len(fails)))
sys.exit(1 if fails else 0)
