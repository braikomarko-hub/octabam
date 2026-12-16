"""MOCKTRON's DSP forms with no stock site (verify_dsp_forms' rule), by source line."""
import pathlib, sys, re, subprocess, tempfile
OB = pathlib.Path("/home/claude/ext/octabam")
sys.path[:0] = [str(OB / "tools"), str(OB / "tools/build")]
import dsp_forms as F
src = pathlib.Path(__file__).resolve().parents[1] / "mocktron.asm"
words, err = F.assemble_words(src)
assert words, err
mine = F.disassemble(words, "800")
stock = F.stock_forms([OB / "out/dsp/payload_A.asm", OB / "out/dsp/payload_B.asm"])
rows = F.register_rows()
bad = {f: ex for f, ex in mine.items() if f not in stock and f not in rows}
with tempfile.NamedTemporaryFile("w", suffix=".txt") as f:
    f.write(words); f.flush()
    dis = subprocess.run([str(F.DIS), "-in", f.name, "-pc", "800"], capture_output=True, text=True).stdout.splitlines()
dis = [m for m in (F.LINE.match(l) for l in dis) if m]
srcl = [(i + 1, l) for i, l in enumerate(src.read_text().splitlines())
        if l.strip() and not l.strip().startswith(";") and not re.match(r"^\S+:", l) and l.split()[0] != "nop"]
for (n, l), m in zip(srcl, dis):
    f = F.form(m.group(2), 2 if m.group(4) else 1)
    if f in bad:
        print(f"{n:5d}  {l.strip():40s} -> {f}")
print(len(bad), "forms to replace of", len(mine), "; words", len(words.split()))
