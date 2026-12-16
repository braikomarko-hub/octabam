"""octabam-ibrida -- octabam (every module, all 14 stock effects, the same demand effects) with the hybrid OCTA-303 loaded
on demand: OCTA303 WIN, the voice's filter, VCA, DIST and output stage on the DSP while a track of the Part is an
OCTA-303 one and the window's third block is free; the whole voice on the ColdFire otherwise (as octabam).

A personal experiment (MaMarko), not a release: built on Sam's octabam layout with these changes only --
  * OCTA303 WIN (and OCTA303 WIN TAIL, payload B's loop in its internal P) in window_demand, the sixth entry: its one
    home is the third block (0x3b820, T3's FX2 slot), shared with MODULATION's first home; DLPUMP gives MODULATION (or
    any demand effect with no other home free) the block, and a DARK REV on T3's FX2 too;
  * the stub's trampolines in the short form (window_compact), which leaves room for the sixth entry: DLCOPY, KEYBUS and
    the loader move up 8 words;
  * the seam's stub in the last words below 0x37f00 (window_stub_at), behind LOAD METER:B; LOAD METER's payload-A copy
    publishes the client's BOUND low byte in its record's byte 15 (build_bus.py), 4 words longer.
Nothing of stock is removed, replaced or shrunk."""
import dataclasses
import importlib.util
import os

_spec = importlib.util.spec_from_file_location(
    "_octabam_remix", os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "octabam", "remix.py"))
_ob = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_ob)
_B = _ob.REMIX

_win = dict(_B.window)
_win.update({"DLCOPY": 0x33DD3, "KEYBUS": 0x33E5D, "OCTA303 WIN": 0x3B820})

REMIX = dataclasses.replace(
    _B,
    name="octabam-ibrida",
    family="mods",
    evidence=(),
    doc=("octabam with the hybrid OCTA-303 loaded on demand (OCTA303 WIN): the voice's filter, VCA, DIST and output "
         "stage on the DSP while the window's third block is free, the whole voice on the ColdFire otherwise."),
    modules=_B.modules + ("OCTA303 WIN", "OCTA303 WIN TAIL"),
    window=tuple(_win.items()),
    window_demand=_B.window_demand + ("OCTA303 WIN",),
    window_loader=0x33E78,
    window_compact=True,
    window_stub_at=(("OCTA303 WIN", 0x37EF7),),
)
