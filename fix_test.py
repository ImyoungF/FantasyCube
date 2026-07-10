import textwrap

path = r"D:\FantasyCube\tests\test_second_release.py"
with open(path, "r", encoding="utf-8") as f:
    content = f.read()

old = '    write_executable(tool_dir / "soffice", """#!/usr/bin/env python3\nimport pathlib, sys\nfrom reportlab.pdfgen import canvas\nargs = sys.argv[1:]\nout = pathlib.Path(args[args.index(\x27--outdir\x27) + 1])\nsource = pathlib.Path(args[-1])\nout.mkdir(parents=True, exist_ok=True)\nc = canvas.Canvas(str(out / (source.stem + \x27.pdf\x27)))\nc.drawString(72, 760, \x27LibreOffice fidelity fixture\x27)\nc.save()\n""")'

new = '    mock_script = textwrap.dedent("""\n        import pathlib, sys\n        from reportlab.pdfgen import canvas\n        args = sys.argv[1:]\n        out = pathlib.Path(args[args.index(\x27--outdir\x27) + 1])\n        source = pathlib.Path(args[-1])\n        out.mkdir(parents=True, exist_ok=True)\n        c = canvas.Canvas(str(out / (source.stem + \x27.pdf\x27)))\n        c.drawString(72, 760, \x27LibreOffice fidelity fixture\x27)\n        c.save()\n        """)\n    write_executable(tool_dir / "soffice", mock_script)'

if old in content:
    content = content.replace(old, new)
    print("Replaced")
else:
    print("OLD NOT FOUND")
    # Try to find it
    idx = content.find('write_executable(tool_dir / "soffice"')
    if idx >= 0:
        print(content[idx:idx+400])

# Add textwrap import
if "import textwrap" not in content:
    content = content.replace("import time", "import textwrap\nimport time")

with open(path, "w", encoding="utf-8") as f:
    f.write(content)
print("Done")
