# SUPERSAW — prototype v0 (4 Dec 2026)

MaMarko's idea (a JP-8000-style super saw as its own machine, with DETN and MIX knobs and chords); the code here was
written by Claude. Not a module yet: the DSP half only, proven on the bench. Nothing here is built into a remix.

- `gen_ssaw.py` generates `ssaw.asm`: up to three notes of seven free-running saws at the per-track source seam
  (the record's format and the voice block are in its docstring). Every instruction form is one OCTA303 SEAM's
  `o3h.asm` uses. 516 P words.
- `ssaw_int.py`: the integer model (`Voice.frame`) and the control side in floats (`control`): Adam Szabo's curves
  (*How to Emulate the Super Saw*, KTH 2010) and a 2-pole high-pass at the lowest note, Q 0.9.
- `gen_vec.py`, `ssawhost.cpp`: the bench (OCTA303 SEAM's `o3hhost.cpp`, one kind of bad record).
- `render_int.py`: the integer model to a wav, measured against the same voice in floats.

## Run

```bash
python3 tools/supersaw/gen_ssaw.py
vendor/dsp56300/build/source/dsp_host/dsp_asm -in tools/supersaw/ssaw.asm -org 4000 -out /tmp/ssaw.bin
(cd tools/supersaw && python3 gen_vec.py /tmp/ssaw_vec.bin 40000)
g++ -O2 -std=c++17 -I vendor/dsp56300/source -I vendor/dsp56300/source/asmjit/src tools/supersaw/ssawhost.cpp -o /tmp/ssawhost \
  vendor/dsp56300/build/source/dsp56kEmu/libdsp56kEmu.a vendor/dsp56300/build/source/dsp56kBase/libdsp56kBase.a \
  vendor/dsp56300/build/source/asmjit/libasmjit.a vendor/dsp56300/build/source/vtuneSdk/libvtuneSdk.a -lpthread -ldl
: > /tmp/empty.hex
/tmp/ssawhost /tmp/ssaw.bin 4000 4000 /tmp/empty.hex /tmp/ssaw_vec.bin A     # and B
```

## Open

- The ColdFire half: the machine in the list, its page (DETN, MIX, CHRD, ...), the notes, the record.
- The seam has one hook and OCTA303 SEAM owns it: SUPERSAW's signature check has to chain from `o3h.asm`'s
  "not ours" exit (a change to `gen_o3h.py`), and the voice block is shared with OCTA303 SEAM's.
- The high-pass's Q22 coefficients are coarse below about 40 Hz (La0: 15 dB against the float twin; La2: 38 dB).
- The cost is a model's (`interlock_scan.py`): 179, 269 and 349 cycles a sample for one, two and three notes. The
  saws use displaced moves; pointer walks and parallel moves would cut it.
- No form check against the stock image (`verify_dsp_forms`) and no run in a remix.
