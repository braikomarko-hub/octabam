"""OCTA303 WIN TAIL -- payload B's copy of OCTA303 WIN's per-sample loop, in the payload's own internal P (its tail,
above the stock records: schema.DspSection.tail), where an instruction costs no wait state.  Core B's pieces call it
from the window code (a long bsr whose displacement the build writes); core A's run the window's own copy.  Resident:
it is uploaded at boot with payload B, and runs only from OCTA303 WIN's code."""
import os
import sys

from remix.schema import Category, DspSection, Evidence, Kind, Level, Module

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "octa303-win"))
import winform as _W  # noqa: E402

MODULE = Module(
    name="octa303-win-tail",
    key="OCTA303 WIN TAIL",
    kind=Kind.HYBRID,
    category=Category.MACHINES,
    author="MaMarko",
    author_url="https://github.com/braikomarko-hub",
    requires=("OCTA303 WIN",),
    doc="Payload B's copy of the window hybrid's per-sample loop, in its internal P (no wait state).",
    evidence=(Evidence(Level.EMULATOR, date="2026-12-16",
                       note="the loop at P:0x1da0 on the dsp56300 emulator, stepped mode: 0 samples differing"),),
    dsp=DspSection(
        asm=_W.TAIL_ASM,
        priority=33,
        payloads=frozenset({"B"}),
        tail=True,
    ),
)
