#!/usr/bin/env python3
"""mashbus.asm from mashbus.tmpl.asm and MOCKTRON's generated code.

    python3 modules/mashbus/gen.py [--check]

MOCKTRON (modules/mocktron/mocktron.asm, Robbie's gen.py's output) is
appended from its message on, as its generator wrote it, with three cuts and
nothing else: a label mk_msgQ at the message (msb_heavy calls it), its
P:$2d5 replay at mk_dxQ (msb_heavy replays its own), and MASHUP's repack at
the head of mk_pubQ (MASHBUS's MAIN read-back is the bus's own). Its frame
loop, the ring and MASHUP's blend, is not taken: msb_heavy runs the chain.
"""
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LABEL = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):", re.M)


MSG = "; ---- the ColdFire's message ----------------------------------------------------\n"
CUTS = (
    ("        move    x:>$206,r0              ; --- displaced ---\n        rts\n", "        rts\n"),
)
REPACK_FROM = "; MASHUP: MAIN's pack again, from the live samples kept in the block (mk_mainQ), over stock's\n"
REPACK_TO = "        jsr     $55a\n"


def mocktron():
    src = (ROOT / "modules/mocktron/mocktron.asm").read_text()
    if src.count(MSG) != 1:
        sys.exit("mocktron.asm: its message's header not found once")
    code = src[src.index(MSG):]
    code = code.replace(MSG, MSG + "mk_msgQ:\n", 1)
    for old, new in CUTS:
        if code.count(old) != 1:
            sys.exit(f"mocktron.asm: expected once: {old!r}")
        code = code.replace(old, new)
    a, b = code.find(REPACK_FROM), code.find(REPACK_TO)
    if a < 0 or b < a or code.count(REPACK_TO) != 1:
        sys.exit("mocktron.asm: MASHUP's repack in mk_pubQ not found")
    code = code[:a] + code[b + len(REPACK_TO):]
    if "mk_mainQ" in code or "$320" in code or "$321" in code:
        sys.exit("mocktron.asm: something of its frame loop or MASHUP's block is left")
    return code.rstrip() + "\n"


def fx():
    """The six's F stage, twice: L with its states at $7df0.., R at $7df8.."""
    body = (HERE / "fx.tmpl.asm").read_text()
    out = []
    for c, base in (("l", 0x7DF0), ("r", 0x7DF8)):
        b = body.replace("{c}", c).replace("{C}", c.upper()).replace("{p}", f"mf{c}_")
        for k in range(7):
            b = b.replace("{S%d}" % k, "$%04x" % (base + k))
        if "{" in b:
            sys.exit("fx.tmpl.asm: a placeholder is left")
        out.append(b)
    return "\n".join(out)


def build():
    t = (HERE / "mashbus.tmpl.asm").read_text()
    out = t.replace("@MOCKTRON@\n", mocktron()).replace("@FX@\n", fx())
    out = out.replace("; GENERATED from mashbus.tmpl.asm by gen.py", "; GENERATED (do not edit) from mashbus.tmpl.asm by gen.py", 1)
    names = LABEL.findall(out)
    dup = {n for n in names if names.count(n) > 1}
    if dup:
        sys.exit(f"labels defined twice: {sorted(dup)}")
    pre = [(a, b) for a in names for b in names if a != b and b.startswith(a)]
    if pre:
        sys.exit(f"a label is another's prefix (dsp_asm resolves by prefix, TRAPS trap-label-prefix): {pre}")
    if re.search(r"\$30000|;\s*(XBUS_GATE|ROTLATCH|ROTINIT|HOSTGUARD|[A-Z]+_OVERRIDE)\b", out):
        sys.exit("a build marker spelled in the source (TRAPS trap-markers)")
    return out


def main():
    out = build()
    path = HERE / "mashbus.asm"
    if "--check" in sys.argv:
        sys.exit(0 if path.exists() and path.read_text() == out else "mashbus.asm is stale: run gen.py")
    path.write_text(out)
    print(f"wrote {path.relative_to(ROOT)}: {out.count(chr(10))} lines")


if __name__ == "__main__":
    main()
