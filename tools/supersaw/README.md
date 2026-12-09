# SAWWW — the benches and generators

MaMarko's idea and name: a JP-8000-style super saw as a machine of its own, with DETN and MIX knobs and chords,
under the Octatrack's AMP page. The code here was written by Claude.

The machine is `modules/sawww` (its README says what it does); the remix `acidsaw` carries it. This folder holds
what generates and proves it. The DSP half rides at the end of OCTA303 SEAM's `o3h.asm`
(`tools/octa303/seam/gen_o3h.py` appends `gen_ssaw.gen(chain=True)`; the 303's "not ours" exit branches to SAWWW's
signature check), with its tables as that section's `ptable2`.

- `gen_ssaw.py` generates `ssaw.asm` (the bench's source, with the seam's entry of its own), the chained lines and
  the tables. The record is the machine's knobs (TUNE with its fraction, DETN, MIX, CHRD, HPF), as ANALOG BD's;
  the DSP works the frame's numbers out of them from its tables, then renders up to three notes of seven
  free-running saws through a 2-pole high-pass. The record's format, the voice block and the chords are in its
  docstring and `CHORDS`.
- `ssaw_int.py`: the integer model (`Voice.frame`), word for word, and `record()`, the ColdFire's side.
- `gen_vec.py`, `ssawhost.cpp`: the bench (OCTA303 SEAM's `o3hhost.cpp`, without its bad-record pass).
- `render_int.py`: the integer model to a wav, measured against the same voice in floats.
- `make_scaffold.py`: writes `modules/sawww/sawww.s` from WAVE CF's machine scaffold (run once; see its docstring).
- `test_sawww_cf.py`: `sw_render` in OCTA303's cfsim rig: the record word for word, the stock call neutral, STOP
  and STOP STOP, a signature that goes, the LFO names, and the pitch functions (FINE OCT GLID PENV VIB) frame by
  frame against the same arithmetic in Python.
- `tools/verify/verify_sawww_port.py`: a SAWWW track through the sequencer under the port (needs `OT_PROJECT`).

## Numbers

- 1,330 P words for `o3h.asm` with SAWWW (OCTA303 alone: 996); its run in aCiDhYb has 1,339.
- 471 table words (the notes' steps, Szabo's detune curve, the gains, the sides' offsets, the chords), 3,226 with
  OCTA303 SEAM's; the stock curve bank holds 4,096 for every module's tables.
- 142 cycles a sample for one note, 223 for a three-note chord (Yves Rosius's `interlock_scan.py`, a model),
  the frame's work included.
- Against the float twin: 77 dB at 27.5 Hz, 82 dB on chords, 88 dB and more elsewhere.

## Run

```bash
(cd tools/supersaw && python3 gen_ssaw.py /tmp/ss_tab.hex && python3 gen_vec.py /tmp/ssaw_vec.bin 40000)
sed -e 's/\$fab1e0/$4840/' -e 's/p:(/x:(/g' tools/supersaw/ssaw.asm > /tmp/ssaw_b.asm
vendor/dsp56300/build/source/dsp_host/dsp_asm -in /tmp/ssaw_b.asm -org 4000 -out /tmp/ssaw.bin
g++ -O2 -std=c++17 -I vendor/dsp56300/source -I vendor/dsp56300/source/asmjit/src tools/supersaw/ssawhost.cpp -o /tmp/ssawhost \
  vendor/dsp56300/build/source/dsp56kEmu/libdsp56kEmu.a vendor/dsp56300/build/source/dsp56kBase/libdsp56kBase.a \
  vendor/dsp56300/build/source/asmjit/libasmjit.a vendor/dsp56300/build/source/vtuneSdk/libvtuneSdk.a -lpthread -ldl
/tmp/ssawhost /tmp/ssaw.bin 4000 4000 /tmp/ss_tab.hex /tmp/ssaw_vec.bin A     # and B
# as the tail of o3h.asm, with OCTA303's own bench beside it:
(cd tools/octa303/seam && python3 gen_o3h.py ../../../modules/octa303-seam/o3h.asm /tmp/o3h_ptab.hex && python3 gen_vec.py /tmp/o3_vec.bin 0 0 60 400 20)
sed -e 's/\$fab1e0/$4840/' -e 's/\$fab2e0/$5303/' -e 's/p:(/x:(/g' modules/octa303-seam/o3h.asm > /tmp/o3h_bench.asm
vendor/dsp56300/build/source/dsp_host/dsp_asm -in /tmp/o3h_bench.asm -org 4000 -out /tmp/o3h_bench.bin
/tmp/ssawhost /tmp/o3h_bench.bin 4000 4000 /tmp/o3h_ptab.hex /tmp/ssaw_vec.bin A
/tmp/o3hhost  /tmp/o3h_bench.bin 4000 4000 /tmp/o3h_ptab.hex /tmp/o3_vec.bin A
```

## Open

- 20 P words are left in OCTA303 SEAM's run in aCiDhYb's layout, and aCiDaToM's largest opening (1,074 words) no
  longer holds the section: a remix without SAWWW would want `o3h.asm` without the tail.
- While a SAWWW track is latched the DSP runs its voice, sounding or not, until STOP or the signature goes.
- The high-pass's f is pi times the note's step, held at 0.9: 1.3 % high at 4 kHz. MIX reads a pair of gains per
  two steps.
- SEQ (`modules/seq`) gives TUNE's note semantics to OCTA303 and WAVE tracks only.
