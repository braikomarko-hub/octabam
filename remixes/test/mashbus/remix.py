"""mashbus: MASHBUS (the master bus: MASHUP on chosen tracks, then MOCKTRON) with USB and STEM REC, for its gate."""

from remix.schema import Evidence, Level, Remix, Pin
from remix import stock

REMIX = Remix(
    name="mashbus",
    family="test", evidence=(Evidence(Level.EMULATOR),),
    doc="MASHBUS, the master bus on payload A: MASHUP and the two filters on the tracks you choose, then MOCKTRON on MAIN, "
        "SPRING REV and DARK REV off the effect lists to make room.",
    modules=("FRAME GUARD", "USB", "MEMORY", "STEM REC", "MASHBUS",
             *(e for e in stock.EFFECTS if e not in ("SPRING REV", "DARK REV"))),
    fallback="NONE",
    settings={("octabam.usb", "TRACKS"): "OFF", ("octabam.usb", "MAIN"): 1, ("octabam.usb", "CUE"): 0,
              ("octabam.usb", "MASTER"): 0, ("octabam.usb", "MIDI"): 1, ("octabam.usb", "IN"): Pin("OFF")},
)
