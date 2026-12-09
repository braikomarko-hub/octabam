"""aCiDsAw: aCiDhYb with SAWWW, MaMarko's super saw machine (tools/supersaw, modules/sawww), on the machine list after OCTA-303,
and CLASS D (modules/classd), a class-D VCA insert, on FX1 and FX2."""
from remix.schema import Evidence, Level, Remix

REMIX = Remix(
    name="acidsaw", family="mods", evidence=(Evidence(Level.BUILD,
        note="aCiDhYb with SAWWW on the machine list; SAWWW's DSP voice and its ColdFire record are proven on their benches (tools/supersaw), the remix is built"),),
    doc="aCiDsAw: aCiDhYb with SAWWW and CLASS D (a class-D VCA insert whose carrier is a note). SAWWW (a super saw machine: seven detuned saws a note, chords, on the DSP at the source) on the machine list after OCTA-303. the hybrid OCTA303 (FM, filter, VCA, MUFF, DIST and output on the DSP) + dEVILish + MORPH (track + UP/DOWN: the scene morph by itself) + KITS + TRACK PATTERNS + MU-SHRM (the Mu-Tron III's photocell on two dirty Sherman-style filters, KEY from any track, GATE) + DISTORX (BOSS SD-1 + Pro Co RAT + Turbo RAT) + VCA160 (the dbx 160, side-chain KEY from any track through KEYBUS) + FET76 (the UREI 1176LN limiter, for the master after VCA160) + LOAD METER + USB AUDIO OUT MASTER + BRAIN (FX presets from the card; switch remixes from the card); DARK REV the one reverb.",
    modules=('OCTA303', 'OCTA303 SEAM', 'SAWWW', 'DEVILISH', 'MORPH', 'STORE', 'USB', 'BRAIN', 'MEMORY', 'FILTER',
             'MU-SHRM', 'DELAY', 'DARK REV', 'DISTORX', 'VCA160', 'KEYBUS', 'FET76', 'CLASS D',
             'LOAD METER', 'TRACK PATTERNS', 'REC CS1 SKIP', 'RECORDER LOOP FIX', 'KITS', 'BATCH_BUGFIXES'),
    fx1=('FILTER', 'MU-SHRM', 'DEVILISH', 'DISTORX', 'VCA160', 'CLASS D'),
    # dB666 is VCA160 now and DISTORX sorts before it: pinned to the ids the author's saved projects use
    ids={"VCA160": 0x1b, "DISTORX": 0x06, "MU-SHRM": 0x0b},
    # The shared window: LOAD METER's DSP half in the gap below 0x37F00 (KEYBUS's words at X:0x37F60..0x37F6F). ACIDV91: AtoMizer and the demand loader (DLCOPY, its stub, DARK REV's guard) are out.
    window=(("LOAD METER", 0x37DA3), ("LOAD METER:B", 0x37E50)),
    fallback='NONE',
    settings={("octabam.usb", "TRACKS"): "OFF", ("octabam.usb", "MAIN"): 0,
              ("octabam.usb", "CUE"): 0, ("octabam.usb", "MASTER"): 1,
              ("octabam.usb", "IN"): "OFF", ("octabam.usb", "MIDI"): 1},
)
