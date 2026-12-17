#!/usr/bin/env python3
"""mashbus.asm from mashbus.tmpl.asm, FET76's and VCA160's generated code.

    python3 modules/mashbus/gen.py [--check]

FET76 and VCA160 are appended as their own generators wrote them, with three
rewrites and nothing else: every label gets a prefix (msbf_, msbv_), every
knob read x:(r6+k) becomes x:(r7+$30+k) (MASHBUS writes the knobs into the
effect's own r7 block, so r6 is never touched at the hook), and VCA160's
table literal $fab1e0 becomes $fab2e0 (DspSection.ptable2). The build then
places both tables as it places any module's.
"""
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LABEL = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):", re.M)


def effect(path, prefix, table):
    src = path.read_text()
    code = src[src.index("\ninit:") + 1:]           # from the first label: the header stays theirs
    labels = LABEL.findall(code)
    for name in sorted(labels, key=len, reverse=True):
        code = re.sub(rf"(?<![A-Za-z0-9_$]){name}(?![A-Za-z0-9_])", prefix + name, code)
    n6 = len(re.findall(r"x:\(r6\+\$([0-9a-f])\)", code))
    code = re.sub(r"x:\(r6\+\$([0-9a-f])\)", lambda m: f"x:(r7+${0x30 + int(m.group(1), 16):02x})", code)
    if re.search(r"\br6\b", code):
        sys.exit(f"{path.name}: r6 used other than x:(r6+k)")
    if code.count("$fab1e0") != 1:
        sys.exit(f"{path.name}: expected one $fab1e0, found {code.count('$fab1e0')}")
    code = code.replace("$fab1e0", table)
    return code.rstrip() + "\n", n6


def build():
    t = (HERE / "mashbus.tmpl.asm").read_text()
    f, nf = effect(ROOT / "modules/fet76/fet76.asm", "msbf_", "$fab1e0")
    v, nv = effect(ROOT / "modules/vca160/vca160.asm", "msbv_", "$fab2e0")
    out = t.replace("@FET76@\n", f).replace("@VCA160@\n", v)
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
    return out, nf, nv


def main():
    out, nf, nv = build()
    path = HERE / "mashbus.asm"
    if "--check" in sys.argv:
        sys.exit(0 if path.exists() and path.read_text() == out else "mashbus.asm is stale: run gen.py")
    path.write_text(out)
    print(f"wrote {path.relative_to(ROOT)}: {out.count(chr(10))} lines; knob reads moved: FET76 {nf}, VCA160 {nv}")


if __name__ == "__main__":
    main()
