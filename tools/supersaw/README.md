# SUPERSAW — prototype v2 (4 Dec 2026)

MaMarko's idea (a JP-8000-style super saw as its own machine, with DETN and MIX knobs and chords); the code here was
written by Claude. Not a module yet: the DSP half only. From v2 it rides at the end of OCTA303 SEAM's `o3h.asm`
(`tools/octa303/seam/gen_o3h.py` appends `gen_ssaw.gen(chain=True)`; the 303's "not ours" exit branches to SUPERSAW's
signature check), so a remix with OCTA303 SEAM carries it; nothing on the ColdFire writes its record yet.

- `gen_ssaw.py` generates `ssaw.asm` (the bench's source, with the seam's entry of its own) and the chained lines:
  up to three notes of seven free-running saws at the per-track source seam (the record's format and the voice
  block are in its docstring). 180 P words alone, 177 more in `o3h.asm` (1,173 words; its run in aCiDhYb has
  1,339). Every instruction form has a stock site or a `CHIP.md` register row (`tools/octa303/seam/forms2.py`,
  with `python3 tools/build/dsp_disasm_all.py` run first).
- `ssaw_int.py`: the integer model (`Voice.frame`) and the control side in floats (`control`): Adam Szabo's curves
  (*How to Emulate the Super Saw*, KTH 2010) and a 2-pole high-pass at the lowest note, Q 0.9 (a state-variable
  filter: hp = x - lp - q bp, bp += f hp, lp += f bp).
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

- The ColdFire half: the machine in the list (or a mode of OCTA303), its page (DETN, MIX, CHRD, ...), the notes,
  the record. `ssaw_int.control` is its model in floats; the unit needs it in integers.
- The cost is a model's (Yves Rosius's `interlock_scan.py`): 143 cycles a sample for one note, 213 for three
  (v0: 179 and 349; v1: 155 and 225), after DSP_AUDIT's rows T14, T16 and T25. About 108 of them do not depend on
  the notes: the record's decode every frame (25 values), the loops' setup, the mix and the high-pass.
- The high-pass's f is held at 0.9 (6.5 kHz): the filter is unstable past about 1.
- No amplitude from the ColdFire: the voice sounds for as long as its record arrives.

## Proven

- `ssawhost`, both payloads, 40,000 frames each: 0 words differing from `ssaw_int.Voice`, alone and as the tail of
  `o3h.asm`; bad records refused, stock records back untouched.
- `o3hhost` on the same `o3h.asm`, both payloads, 24,000 frames: OCTA303's records render as before, 0 differing.
- Against the same voice in floats (`render_int.py`): 76 dB at 27.5 Hz, 85 dB at 110 Hz, 81 dB on chords (the
  biquad of v0/v1: 15 dB at 27.5 Hz).
- `make bus REMIX=acidhyb`, `verify_dsp_forms.py acidhyb` and `verify_dirty_state.py acidhyb` pass.
