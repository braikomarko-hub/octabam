"""mashup-mocktron: MASHUP with MOCKTRON (which it needs) on the stock Octatrack, SPRING REV off the effect lists to make room for MOCKTRON: a trig mode in DELAY CONTROL's place (FUNC + UP / DOWN)."""

from remix.schema import Evidence, Level, Remix, Pin
from remix import stock

REMIX = Remix(
    name="mashup",
    family="test", evidence=(Evidence(Level.EMULATOR),),
    doc="MASHUP with MOCKTRON (which it needs) on the stock Octatrack, SPRING REV off the effect lists to make room for MOCKTRON: a trig mode in DELAY CONTROL's place (FUNC + UP / DOWN).",
    modules=("FRAME GUARD", "USB", "MEMORY", "STEM REC", "MOCKTRON", "MASHUP",
             *(e for e in stock.EFFECTS if e not in ("SPRING REV",))),
    fallback="NONE",
    settings={("octabam.usb", "TRACKS"): "OFF", ("octabam.usb", "MAIN"): 1, ("octabam.usb", "CUE"): 0,
              ("octabam.usb", "MASTER"): 0, ("octabam.usb", "MIDI"): 1, ("octabam.usb", "IN"): Pin("OFF")},
)
