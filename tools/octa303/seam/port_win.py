"""The window form end to end under the port (docs IBRIDA_FINESTRA, step 4): one project on two images -- the window
remix (octabam-ibrida: OCTA303 WIN loaded on demand) and the remix without it (octabam: the voice on the ColdFire) --
with OCTA-303 on T1 (core B) and T5 (core A), every step, CUT/RES/ENV/ACC 127, 300 BPM.

On the window image it checks, at the end of the run:
  - DLPUMP loaded the hybrid with the Part, before the first note (o3_dl_used): dl_o3_live = 1;
  - the copier bound it: its entry x:$33dcb (k = 5) = BOUND, init, proc, span, counters, seen from both cores, and
    the window holds its code word for word (P:0x3b820..);
  - the DSP confirmed it to the ColdFire: LOAD METER's byte 15 = $ed (lm_dsp+44);
  - both voices went to the DSP (H_MODE 1 on T1 and T5): the first note was a quiet start and each DSP had room;
  - core 1 ran its loop in payload B's tail (a DSP PC watch on the tail's first word), core 0 the window's;
  - no ILLEGAL, the run reached its end;
and compares the two main outs: the DSP's chain (v10's) and the ColdFire's (v11's lean) are not bit-exact, so the
comparison is the error against the signal, not equality.
usage (worktree root): port_win.py IMAGE_WIN IMAGE_CF PROJECT [frames] [CF_LM_DSP]
  (CF_LM_DSP: lm_dsp's address in the ColdFire image's runtime, to compare LOAD METER's bad records with it)
The transport starts after a pre-roll of PRE_ROLL frames (0.73 s), as a set played after its project is loaded: the
hybrid is loaded with the Part, so the first note is a quiet start.
What it cannot see: the port runs a frame when its work is done (no cycle limit) and has no wait states, so the
LOAD METER figures it gives are not the chip's; the cycles were counted on the bench (step 2b)."""
import json, math, os, pathlib, re, subprocess, sys, wave

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/harness")); sys.path.insert(0, str(ROOT / "tools/hw"))
from ab_fixture import prepare  # noqa: E402
import ot_project as otp  # noqa: E402

O3 = (0, 4)                                 # T1 (core B, payload B: the tail) and T5 (core A, payload A: the window)
BPM_X24 = 7200
ENTRY = 0x33DA3 + 8 * 5                      # OCTA303 WIN is window_demand's sixth (k = 5)
HOME = 0x3B820
H_MODE = 228
FAILS = []
PRE_ROLL = 2000                             # frames before the transport start (2,756 a second)


def check(what, ok, info=""):
    print(f"  [{'PASS' if ok else 'FAIL'}] {what}" + (f"  {info}" if info else ""), flush=True)
    if not ok:
        FAILS.append(what)


def fixture(src, out):
    d = prepare(src, out / "RIG")
    for path in sorted(d.glob("bank*.work")):
        def mutate(data):
            for part in range(8):
                base = otp.PART_BASE + part * otp.PART_STRIDE + 9
                for t in O3:
                    data[base + 0x22 + t] = 1
                    data[base + 60 + 30 * t:base + 63 + 30 * t] = b"TB\x01"
        otp._bank_write(d, int(path.stem[4:]), mutate, guard=False)
    locks = {str(s): {"S1": 127, "S2": 127, "S3": 127, "S5": 127} for s in range(1, 17)}
    spec = {"banks": "all", "patterns": {"all": {"tracks": {
        str(t + 1): {"trigs": list(range(1, 17)), "locks": {"playback": locks}} for t in O3}}}}
    (out / "spec.json").write_text(json.dumps(spec))
    subprocess.run([sys.executable, str(ROOT / "tools/hw/ot_spec.py"), "apply", str(d), str(out / "spec.json")],
                   check=True, stdout=subprocess.DEVNULL)
    for p in d.glob("project.*"):
        raw = p.read_bytes()
        raw, n = re.subn(rb"(?m)^TEMPOx24=[^\r\n]*", b"TEMPOx24=" + str(BPM_X24).encode(), raw)
        assert n, f"{p.name}: no TEMPOx24"
        p.write_bytes(raw)
    card = out / "card.img"
    subprocess.run([sys.executable, str(ROOT / "tools/emu/ot_emu/stage_card.py"), str(d), "OCTABAM", "RIG",
                    "--tree", str(out / "tree"), "--out", str(card)], check=True, stdout=subprocess.DEVNULL)
    return card


def syms():
    """the runtime's addresses (the last build's: the window image must be the last one built)"""
    nm = subprocess.run(["m68k-elf-nm", str(ROOT / "out/platform/runtime/runtime.elf")], capture_output=True,
                        text=True, check=True).stdout
    s = {}
    for ln in nm.splitlines():
        f = ln.split()
        if len(f) == 3:
            s[f[2]] = int(f[0], 16)
    return s


def run(img, card, out, tag, frames, extra):
    wav = out / f"{tag}.wav"
    cmd = [str(ROOT / "out/emu/ot_emu"), "--image", str(img), "--card", str(card), "--set", "OCTABAM", "--project", "RIG",
           "--sequencer", "--internal-clock", "--frames", str(frames), "--load-ms", "90000", "--dsp", "--main-level", "64",
           "--audio-out", str(wav), "--pre-roll", str(PRE_ROLL)] + extra
    log = out / f"{tag}.log"
    with log.open("w") as fh:
        r = subprocess.run(cmd, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT, timeout=5400)
    return r.returncode, log.read_text(errors="replace"), wav


def samples(path):
    w = wave.open(str(path)); ch, sw, n = w.getnchannels(), w.getsampwidth(), w.getnframes()
    d = w.readframes(n); w.close()
    top = 1 << (8 * sw - 1)
    out = []
    for c in range(ch):
        v = [int.from_bytes(d[(k * ch + c) * sw:(k * ch + c + 1) * sw], "little") for k in range(n)]
        out.append([x - 2 * top if x & top else x for x in v])
    return out


def main():
    win, cf, proj = sys.argv[1:4]
    frames = int(sys.argv[4]) if len(sys.argv) > 4 else 3000
    out = ROOT / "out/octa303/port-win"; out.mkdir(parents=True, exist_ok=True)
    card = fixture(proj, out)
    S = syms()
    words = json.loads((ROOT / "out/dsp/demand_records.json").read_text())["OCTA303 WIN"]["words"]
    tail = 0x1D9F
    dumps = {"live": (S["dl_o3_live"], 4), "lmd": (S["lm_dsp"], 48), "hyb": (S["o3_hyb"], 2048)}
    md = ";".join(f"{a:#x},{n}={out / (k + '.bin')}" for k, (a, n) in dumps.items())
    peek = (f"1:X:{ENTRY:x},8;0:X:{ENTRY:x},8;1:P:{HOME:x},{len(words)};0:P:{HOME:x},{len(words)};"
            f"0:X:7c00,4;1:X:7c00,4")
    print(f"window image {win}: the hybrid's loop on core 1 at P:0x{tail:x} (the tail), the entry x:${ENTRY:x}")
    rc, lg, wav_w = run(win, card, out, "win", frames, ["--mem-dump", md, "--dsp-peek", peek,
                                                        "--dsp-pcwatch", f"1:{tail:x}"])
    print("window image: exit %d, ended %s, loaded %s" % (rc, "run ended REACHED" in lg, "LOAD PROJECT handled" in lg))
    check("the window image's run reached its end with the project loaded, no ILLEGAL",
          "run ended REACHED" in lg and "LOAD PROJECT handled" in lg and "ILLEGAL" not in lg)

    def pk(core, space, addr):
        m = re.search(rf"core {core} {space}:0x0*{addr:x}:([^\n]*)", lg)
        return [int(t, 16) for t in m.group(1).split()] if m else []
    live = int.from_bytes((out / "live.bin").read_bytes()[:4], "big")
    lmd = (out / "lmd.bin").read_bytes()
    lw = [int.from_bytes(lmd[i:i + 4], "big") for i in range(0, 48, 4)]
    hyb = (out / "hyb.bin").read_bytes()
    hm = [int.from_bytes(hyb[256 * t + H_MODE:256 * t + H_MODE + 4], "big") for t in range(8)]
    check("DLPUMP keeps the hybrid loaded (dl_o3_live)", live == 1, f"dl_o3_live = {live}")
    for c in (1, 0):
        e = pk(c, "X", ENTRY)
        check(f"core {c}: the entry is bound, its span the home", e[:1] == [0xB0A5ED] and e[3:5] == [HOME, HOME + len(words)],
              " ".join(f"{w:06x}" for w in e))
        code = pk(c, "P", HOME)
        check(f"core {c}: the window holds the hybrid's code and tables word for word", code == words,
              f"{sum(1 for a, b in zip(code, words) if a != b)} of {len(words)} differ, {len(code)} read")
    e1 = pk(1, "X", ENTRY)
    check("the copier received, refused and published (DLPROBE's counters): three sends, none refused",
          e1[5:8] == [3, 0, 3], f"{e1[5:8]}")
    check("the DSP confirms it to the ColdFire: LOAD METER's byte 15 is $ed (lm_dsp+44)", lw[11] == 0xED,
          f"lm_dsp: good {lw[0]}, bad {lw[1]}, core0 {lw[2]}/{lw[3]}, core1 {lw[4]}/{lw[5]}, byte 15 0x{lw[11]:02x}")
    bad_w = lw[1]
    check("T1 (core B) and T5 (core A) are on the DSP (H_MODE)", hm[0] == 1 and hm[4] == 1, f"H_MODE {hm}")
    m = re.search(r"dsp pcwatch:[^\n]*\n((?: +\d+ [^\n]*\n)*)", lg)
    arr = len(m.group(1).splitlines()) if m else 0
    check("core 1 runs the loop in payload B's tail", arr > 0, f"arrivals at P:0x{tail:x}: {arr}")

    cfl = int(sys.argv[5], 16) if len(sys.argv) > 5 else None
    rc2, lg2, wav_c = run(cf, card, out, "cf", frames, ["--mem-dump", f"{cfl:#x},48={out / 'lmd_cf.bin'}"] if cfl else [])
    check("the ColdFire image's run reached its end", "run ended REACHED" in lg2 and "ILLEGAL" not in lg2)
    if cfl:
        lc = (out / "lmd_cf.bin").read_bytes()
        good_c, bad_c = int.from_bytes(lc[0:4], "big"), int.from_bytes(lc[4:8], "big")
        check("LOAD METER's bad records: no more than the ColdFire image's (the added byte breaks no record)",
              bad_w <= bad_c and lw[0] > 100, f"window image good {lw[0]} bad {bad_w}; ColdFire image good {good_c} bad {bad_c}")
    for core in (0, 1):
        pa, pb = pathlib.Path(f"{wav_w}_core{core}.wav"), pathlib.Path(f"{wav_c}_core{core}.wav")
        if not pa.is_file() or not pb.is_file():
            print(f"  (no main out of core {core})")
            continue
        A, B = samples(pa), samples(pb)
        for c in range(len(A)):
            if not any(A[c]) and not any(B[c]):
                continue
            # the two runs start their sound at different sample counts (the boot and the load are not the same
            # length): aligned at each one's first sound
            fa = next((i for i, x in enumerate(A[c]) if x), 0); fb = next((i for i, x in enumerate(B[c]) if x), 0)
            a, b = A[c][fa:], B[c][fb:]
            n = min(len(a), len(b))
            sig = math.sqrt(sum(x * x for x in b[:n]) / max(n, 1))
            best = 0
            diff = [a[k] - b[k] for k in range(n)]
            err = math.sqrt(sum(d * d for d in diff) / max(len(diff), 1))
            ratio = 20 * math.log10(err / sig) if err and sig else -999
            print(f"  core {core} ch {c}: rms signal {sig:.0f}, rms difference {err:.1f} ({ratio:.1f} dB) at lag {best:+d}, "
                  f"max |difference| {max(map(abs, diff)) if diff else 0}")
            check(f"core {core} ch {c}: the window image sounds as the ColdFire's (difference under -40 dB of the signal)",
                  sig > 0 and ratio < -40, f"{ratio:.1f} dB")
    print("PASS" if not FAILS else f"FAIL ({len(FAILS)})")
    sys.exit(1 if FAILS else 0)


def main_yield():
    """--yield IMAGE_WIN PROJECT: the hybrid loaded and both voices on the DSP; then COMPRESSOR on T2 (its side-chain,
    SIDECHAIN_COMPRESSOR, takes the fourth block, its only home) and later MODULATION on T3, whose homes are the third
    block (the hybrid's) and the fourth (SC's): DLPUMP withdraws the hybrid at once, MODULATION loads into the third
    block, and the voices go back to the ColdFire and keep playing."""
    sys.path.insert(0, str(ROOT / "tools/verify"))
    import verify_dlload as V
    win, proj = sys.argv[2:4]
    frames = 6000
    out = ROOT / "out/octa303/port-win-yield"; out.mkdir(parents=True, exist_ok=True)
    card = fixture(proj, out)
    S = syms()
    dem = json.loads((ROOT / "out/dsp/demand_records.json").read_text())
    md = ";".join(f"{a:#x},{n}={out / (k + '.bin')}" for k, (a, n) in
                  {"live": (S["dl_o3_live"], 4), "lmd": (S["lm_dsp"], 48), "hyb": (S["o3_hyb"], 2048)}.items())
    peek = ";".join(f"1:X:{0x33DA3 + 8 * k:x},8" for k in range(6))
    steps = ["--step", "600:poke:" + V.poke(V.FX1_LIVE, V.FX1_PART, 1, 0x18),
             "--step", "2000:poke:" + V.poke(V.FX1_LIVE, V.FX1_PART, 2, 0x0E)]
    rc, lg, wav = run(win, card, out, "yield", frames, ["--mem-dump", md, "--dsp-peek", peek] + steps)
    check("the run reached its end with the project loaded, no ILLEGAL",
          "run ended REACHED" in lg and "LOAD PROJECT handled" in lg and "ILLEGAL" not in lg)

    def pk(k):
        m = re.search(rf"core 1 X:0x0*{0x33DA3 + 8 * k:x}:([^\n]*)", lg)
        return [int(t, 16) for t in m.group(1).split()] if m else []
    order = list(json.loads((ROOT / "out/dsp/demand_records.json").read_text()))
    e_mod, e_sc, e_o3 = pk(0), pk(3), pk(5)
    check("SIDECHAIN_COMPRESSOR is loaded in the fourth block", e_sc[:1] == [0xB0A5ED] and e_sc[3:4] == [0x3F820],
          " ".join(f"{w:06x}" for w in e_sc))
    check("MODULATION is loaded in the third block, the hybrid's", e_mod[:1] == [0xB0A5ED] and e_mod[3:4] == [0x3B820],
          " ".join(f"{w:06x}" for w in e_mod))
    check("the hybrid is withdrawn (its entry unbound, its span empty)", e_o3[:1] == [0] and e_o3[3:5] == [0, 0],
          " ".join(f"{w:06x}" for w in e_o3))
    live = int.from_bytes((out / "live.bin").read_bytes()[:4], "big")
    lmd = (out / "lmd.bin").read_bytes()
    hyb = (out / "hyb.bin").read_bytes()
    hm = [int.from_bytes(hyb[256 * t + H_MODE:256 * t + H_MODE + 4], "big") for t in range(8)]
    check("DLPUMP no longer keeps it (dl_o3_live 0), the DSP no longer confirms it (byte 15 0)",
          live == 0 and lmd[47] == 0, f"dl_o3_live {live}, byte 15 0x{lmd[47]:02x}")
    check("both voices are back on the ColdFire (H_MODE 0)", not any(hm), f"H_MODE {hm}")
    A = samples(pathlib.Path(f"{wav}_core0.wav"))
    ch = next((c for c in range(len(A)) if any(A[c])), None)
    if ch is not None:
        a = A[ch]; f0 = next(i for i, x in enumerate(a) if x)
        tail = a[f0 + int(frames * 16 * 0.8):]
        check("the voices keep playing after the switch (the last fifth of the run is not silent)",
              sum(1 for x in tail if x) > len(tail) // 4, f"{sum(1 for x in tail if x)} of {len(tail)} samples non-zero")
    else:
        check("the run has sound", False)
    print("PASS" if not FAILS else f"FAIL ({len(FAILS)})")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main_yield() if sys.argv[1:2] == ["--yield"] else main()
