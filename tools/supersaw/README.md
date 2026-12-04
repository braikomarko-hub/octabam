# SUPERSAW — prototype v1 (4 Dec 2026)

MaMarko's idea (a JP-8000-style super saw as its own machine, with DETN and MIX knobs and chords); the code here was
written by Claude. Not a module yet: the DSP half only, proven on the bench. Nothing here is built into a remix.

- `gen_ssaw.py` generates `ssaw.asm`: up to three notes of seven free-running saws at the per-track source seam
  (the record's format and the voice block are in its docstring). 189 P words (v0, unrolled: 516; aCiDhYb's
  largest free run is 343). Every instruction form has a stock site or a `CHIP.md` register row
  (`tools/octa303/seam/forms2.py`, with `python3 tools/build/dsp_disasm_all.py` run first).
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
- The cost is a model's (Yves Rosius's `interlock_scan.py`): 155, 190 and 225 cycles a sample for one, two and
  three notes (v0: 179, 269, 349), after DSP_AUDIT's rows T14 (walked pointers), T16 (the next step loaded beside
  the add) and T25 (the sum takes the saw before, between an add and its move). About 120 of them do not depend on
  the notes: the record's decode every frame, the loops' setup, the mix and the high-pass.
- No run in a remix.
