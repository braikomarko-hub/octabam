"""acidkits -- acidmash with KITS in CLYPS' place: two hybrid OCTA-303 tracks with dEVILish and DISTORX, MORPH, ONEHANDFILL with FILLER, KITS with DIRECT JUMP KYOTI, the master bus (MASHUP on the tracks you choose, then MOCKTRON on MAIN), FILTER and DARK REV, ATOMIZER loaded on demand."""
from remix.schema import Pin, Remix

REMIX = Remix(
    name="acidkits",
    image_name="ACIDKITS",
    family="mods",
    doc="aCiDmAsH (MaMarko): the hybrid OCTA-303 (OCTA303 SEAM) + dEVILish + DISTORX (BOSS SD-1, Pro Co RAT, "
        "Turbo RAT), MORPH, ONEHANDFILL ([PAGE] alone holds FILL) with FILLER (which tracks play FILL, per "
        "pattern), Sam's KITS (255 Kits per project, one per pattern; LOAD KIT and SAVE KIT on PART) with Zac Kyoti's DIRECT JUMP KYOTI, MASHBUS (the master "
        "bus: Robbie's MASHUP on the tracks you choose, beat repeats, scrambles, half time, rolls, backspin and "
        "flux in DELAY CONTROL's place, with MaMarko's LP DOWN and HP BUILD; then "
        "Robbie's MOCKTRON on MAIN: [MIX] twice, YES for the tracks), the stock FILTER, DARK REV and DELAY, "
        "ATOMIZER loaded on demand, BRAIN with LOAD METER, USB audio out, FRAME GUARD, and Sam's ColdFire fixes: DELAY REST, "
        "PART SRAM, PART SWITCH FIX, REC CS1 SKIP, RECORDER LOOP FIX, SAMPLE ADVANCE, SLIDE REST, LOCK SKIP, SCENE REST, "
        "FRAME LOOPS, LFO REST, LFO RELOAD, TIMER FIX and CLOCK FIX.",
    modules=('OCTA303', 'OCTA303 SEAM', 'ONEHANDFILL', 'FILLER', 'DEVILISH', 'MORPH', 'STORE',
             'KITS', 'DIRECT_JUMP_KYOTI', 'BRAIN', 'BATCH_BUGFIXES',
             'FRAME GUARD', 'USB', 'MEMORY', 'STEM REC', 'MASHBUS',
             'FILTER', 'DARK REV', 'DELAY', 'ATOMIZER', 'DLPUMP', 'DLCOPY',
             'DISTORX', 'LOAD METER', 'DELAY REST', 'PART SRAM',
             'PART SWITCH FIX', 'REC CS1 SKIP', 'RECORDER LOOP FIX', 'SAMPLE ADVANCE', 'SLIDE REST',
             'LOCK SKIP', 'SCENE REST', 'FRAME LOOPS', 'LFO REST', 'LFO RELOAD', 'TIMER FIX', 'CLOCK FIX'),
    fx1=('FILTER', 'DEVILISH', 'DISTORX'),
    # the ids MaMarko's saved projects use (aCiDwAvE)
    ids={"DISTORX": 0x06},
    # FILTER and DARK REV keep their stock DSP words, so AtoMizer's 1,758 words no longer fit payload A's
    # donor run beside MASHBUS (ACIDMASH 5: FREE 673). It goes back to the shared window, loaded on demand,
    # as in aCiDtRacK ACIDV80-90 (branch acidtrack12): DLCOPY, the stub and DARK REV's guard at the top of
    # T7's FX2 slot, AtoMizer's code at +$1000 of T8's.
    window=(("DLCOPY", 0x33DC3), ("ATOMIZER", 0x35000)),
    window_demand=("ATOMIZER",),
    # a second home, at the top of T4's FX2 slot (the fourth block: 0x3f820..0x3ff28, under the 0x3fff0 floor): when a
    # DARK REV sits on T8's FX2, the loader puts AtoMizer there instead, and moves it when a DARK REV arrives on either
    # track (docs/contributing/DEMAND_LOADER.md). An AtoMizer on the track whose block holds the code stays dry.
    window_homes=(("ATOMIZER", 0x3F820),),
    window_guard=("DARK REV",),
    window_loader=0x33E68,
    fallback='NONE',
    settings={("octabam.usb", "TRACKS"): "OFF", ("octabam.usb", "MAIN"): 1,
              ("octabam.usb", "CUE"): 0, ("octabam.usb", "MASTER"): 0,
              ("octabam.usb", "IN"): Pin("OFF"), ("octabam.usb", "MIDI"): 1},
)
