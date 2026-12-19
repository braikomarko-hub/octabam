"""acidmash -- MaMarko's acid rig with MASHBUS: two hybrid OCTA-303 tracks with dEVILish and DISTORX, MORPH, ONEHANDFILL with FILLER, and the master bus: MASHUP on the tracks you choose, then MOCKTRON on MAIN."""
from remix.schema import Remix

REMIX = Remix(
    name="acidmash",
    image_name="ACIDMASH",
    family="mods",
    doc="aCiDmAsH (MaMarko): the hybrid OCTA-303 (OCTA303 SEAM) + dEVILish + DISTORX (BOSS SD-1, Pro Co RAT, "
        "Turbo RAT), MORPH, ONEHANDFILL ([PAGE] alone holds FILL) with FILLER (which tracks play FILL, per "
        "pattern), MASHBUS (the master bus: Robbie's MASHUP on the tracks you choose, beat repeats, scrambles, "
        "half time, rolls, backspin and flux in DELAY CONTROL's place, with MaMarko's six: LP DOWN, HP BUILD, "
        "WAH, GATE, ECO, CRUSH; then Robbie's MOCKTRON on MAIN: [MIX] "
        "twice, YES for the tracks), ATOMIZER, the stock DELAY, LOAD METER, USB audio out and FRAME GUARD.",
    modules=('OCTA303', 'OCTA303 SEAM', 'ONEHANDFILL', 'FILLER', 'DEVILISH', 'MORPH', 'STORE',
             'FRAME GUARD', 'USB', 'MEMORY', 'STEM REC', 'MASHBUS',
             'DELAY', 'ATOMIZER', 'DISTORX', 'LOAD METER', 'DELAY REST', 'PART SRAM'),
    fx1=('DEVILISH', 'DISTORX'),
    # the ids MaMarko's saved projects use (aCiDwAvE)
    ids={"DISTORX": 0x06},
    fallback='NONE',
    settings={("octabam.usb", "TRACKS"): "OFF", ("octabam.usb", "MAIN"): 1,
              ("octabam.usb", "CUE"): 0, ("octabam.usb", "MASTER"): 0,
              ("octabam.usb", "IN"): "OFF", ("octabam.usb", "MIDI"): 1},
)
