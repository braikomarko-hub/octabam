"""OCTA303 WIN -- the hybrid OCTA-303's DSP half (OCTA303 SEAM's) loaded on demand into the shared window: the classic
voice (no FM, no MUFF; DIST and DRIV stay), its tables read through X, payload B's per-sample loop in its tail (OCTA303
WIN TAIL).  One copy in the window serves both cores (o3h picks its return from ssh).

DLPUMP loads it while a track of the Part is an OCTA-303 one (octa303.s o3_dl_used) into its one home, the third block
(P:0x3b820, T3's FX2 slot), and withdraws it 10 s after the last one goes, or at once when a stock reverb that reaches it
(DARK REV on T3's FX2) or a demand effect with no other home free wants the block.  Until it is loaded, and whenever it
is not, the ColdFire renders the whole voice (octa303.s O3_WIN): the record goes to the DSP only while DLPUMP keeps the
code loaded and the DSP confirms it (LOAD METER's record byte 15 = the low byte of the entry's BOUND word).

The seam's stub (Remix.window_stub_at) replays the stock `move a,x:>$20e` first and enters the body after its own copy
of it; the build writes it (build_bus.py, a demand client's stub)."""
import os
import sys

from remix.schema import Category, Claims, DspHook, DspRange, DspSection, Evidence, Gate, Kind, Level, Module

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import winform as _W  # noqa: E402  (writes out/octa303_win/)

MODULE = Module(
    name="octa303-win",
    key="OCTA303 WIN",
    kind=Kind.HYBRID,
    category=Category.MACHINES,
    author="MaMarko",
    author_url="https://github.com/braikomarko-hub",
    requires=("OCTA303", "OCTA303 WIN TAIL", "DLPUMP", "DLCOPY", "LOAD METER"),
    doc=("The hybrid OCTA-303 loaded on demand into the shared window: the classic voice's filter, VCA, DIST and "
         "output stage (DRIV) on the DSP while it is loaded, the whole voice on the ColdFire otherwise."),
    evidence=(Evidence(Level.EMULATOR, date="2026-12-16", ref="tools/octa303/seam/test_win_cf.py",
                       note="the DSP half (gen_o3h CLASSIC, XREAD, TAILB) on the dsp56300 emulator at 0x3b820 and in "
                            "payload B's tail, 0 samples differing from ref303 (both cores); the ColdFire's choice in "
                            "cfsim against hyb.Voice(win=True), 16 checks"),),
    gates=(Gate("tools/octa303/seam/test_win_cf.py", remix_arg=False),),
    claims=Claims(dsp_ranges=(
        DspRange("x", 0x7C00, 0x100, "the four voices' blocks (64 words a voice at 2 * x:$418), in stock's "
                                     "unreferenced X:$7a92-$7fff"),
    )),
    dsp=DspSection(
        asm=_W.WIN_ASM,
        priority=32,
        payloads=frozenset({"A", "B"}),
        ptable=_W.PTABLE,
        hooks=(DspHook({"A": 0x39C, "B": 0x1A2}, (0x567000, 0x00020E), "oh01s",
                       "the per-track source seam: a signed OCTA303 record renders the voice into X:0 and continues "
                       "after the source (while the window code is loaded; otherwise the stock instruction)"),),
    ),
)
