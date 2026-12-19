"""MASHBUS -- the master bus of payload A: MASHUP on the tracks you choose, then MOCKTRON, on MAIN.

Derived from Robbie's MASHUP and MOCKTRON (GPL-2.0-or-later): MASHUP's ring and voices on the ColdFire, its
block to core 0 each frame through the USB module's state-7 transfer; MOCKTRON's page and messages on the
ColdFire, its chain on core 0. The DSP half takes MAIN out at P:$2d5 (MOCKTRON's place, straight after core 0
mixes MAIN), replaces only the chosen tracks' share with MASHUP's sound and runs MOCKTRON's chain at P:$35d,
and puts the result in a frame later. Code written by Claude (Anthropic).
"""
from remix.schema import (Category, Claims, Detour, DramRegion, DspHook, DspRange, DspSection, Evidence, Gate, Kind,
                          Level, Linked, Module, Poke, YBase)

H = bytes.fromhex

MODULE = Module(
    name="mashbus", key="MASHBUS", kind=Kind.HYBRID,
    category=Category.BUS, author="MaMarko", author_url="https://github.com/braikomarko-hub",
    evidence=(Evidence(Level.EMULATOR, ref="verify_mashbus",
                       note="code by Claude (Anthropic); under the port: MAIN a frame late against the stems, "
                            "MASHUP and the six on chosen tracks, MOCKTRON's page and its gain on the bus"),),
    doc="The master bus: MASHUP and MaMarko's six (LP DOWN, HP BUILD, WAH, GATE, ECO, CRUSH on trig keys 1, 3, 5, "
        "6, 13, 14) on the tracks you choose, then MOCKTRON on MAIN; [MIX] twice for MOCKTRON's page, "
        "YES there for the tracks.",
    linked=(Linked("msb", "modules/mashbus/mashbus_unit.s", cpu="5475", dram=True),),
    detours=(
        Detour(0x400502C8, H("2f022f084eb9400404b0"), "msb", "mu_keyd",
               "the trig keys in DELAY CONTROL: MASHUP's", pad_to=10),
        Detour(0x40044392, H("240f068200000024"), "msb", "mu_ledd",
               "the trig LEDs in DELAY CONTROL: MASHUP's colours", pad_to=8),
        Detour(0x400451EE, H("42a748780007"), "msb", "mu_paneld",
               "the trig mode panel in DELAY CONTROL: what the held keys play, the keys"),
        Detour(0x40035FE2, H("2039460d1708"), target=0x4003601A,
               note="the trig mode title's right-hand 1:n (DELAY CONTROL's): none"),
        Detour(0x4007D468, H("4ab9460e7424"), "msb", "msb_mix",
               "the MIXER toggle ([MIX]): MIXER up opens MOCKTRON's page, a page closes; another key, stock"),
        Detour(0x4000D2E6, H("207980003c10"), "msb", "mk_fw",
               "the frame builder, fetching the level page for its last stock halfwords: MOCKTRON's message into $37..$3f"),
    ),
    pokes=(Poke(0x400B5381, b"DELAY CTRL\0", b"MASHUP\0\0\0\0\0", "the trig mode's name"),),
    dram_regions=(DramRegion("mu_ring", 524288 * 4), DramRegion("msb_echo", 131072 * 4)),
    dsp=DspSection(
        asm="modules/mashbus/mashbus.asm",
        priority=19,
        payloads=frozenset({"A"}),
        ybase=YBase.NEVER,
        hooks=(DspHook({"A": 0x2D5}, (0x60F000, 0x000206), "msb_main",
                       "core 0, MAIN mixed, before the recorders' pack and the cue mix: the frame out, "
                       "the last frame's result in"),
               DspHook({"A": 0x35D}, (0x60F000, 0x000207), "msb_heavy",
                       "core 0, after the cue mix: the frame taken out through MASHUP and MOCKTRON"),
               DspHook({"A": 0x2EE}, (0x61F000, 0x000203), "mk_pubQ",
                       "core 0, after the MAIN pack: MOCKTRON's SAFETY light in MAIN's longs 23..25"),),
    ),
    claims=Claims(dsp_ranges=(
        DspRange("x", 0x7D00, 0x100, "MASHBUS: the frame out and the result, its state, the frame's MAIN gains, "
                                    "in stock's unreferenced X:$7a92-$7fff (no DMA in its 8K block)"),
        DspRange("y", 0x0C00, 0x80, "MASHBUS: MOCKTRON's two channel blocks, and a sample's chosen gains in "
                                    "words of them MOCKTRON leaves alone"),),
        sram=((0x100F85F0, 16, "MASHBUS: MOCKTRON's six settings, kept over a power-off (MOCKTRON's own format)"),
              (0x100F8600, 16, "MASHBUS: the tracks MASHUP takes, kept over a power-off"),)),
    gates=(Gate("tools/verify/verify_mashbus.py", stage="image", venv=True, project=True),),
    requires=("USB", "STEM REC"),
    conflicts=(("MOCKTRON", "MASHBUS carries MOCKTRON (its page, messages and chain) on its own bus"),
               ("MASHUP", "MASHBUS carries its own MASHUP (Robbie's, rebuilt for the chosen tracks)")),
)
