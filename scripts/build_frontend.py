"""Build the React frontend and atomically synchronize it into app/static."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "pdf-toolbox-pro"
STATIC = ROOT / "app" / "static"


def run(command: list[str], cwd: Path) -> None:
    subprocess.run(command, cwd=cwd, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install", action="store_true", help="run npm ci before lint/build")
    args = parser.parse_args()

    if args.install:
        run(["npm", "ci", "--ignore-scripts"], FRONTEND)
    run(["npm", "run", "lint"], FRONTEND)
    run(["npm", "run", "build"], FRONTEND)

    dist = FRONTEND / "dist"
    if not (dist / "index.html").is_file():
        raise FileNotFoundError("Vite did not create dist/index.html")

    with tempfile.TemporaryDirectory(prefix="fantasycube-static-") as temporary:
        staged = Path(temporary) / "static"
        shutil.copytree(dist, staged)
        backup = STATIC.with_name(STATIC.name + ".previous")
        shutil.rmtree(backup, ignore_errors=True)
        if STATIC.exists():
            STATIC.replace(backup)
        try:
            staged.replace(STATIC)
        except Exception:
            shutil.rmtree(STATIC, ignore_errors=True)
            if backup.exists():
                backup.replace(STATIC)
            raise
        shutil.rmtree(backup, ignore_errors=True)

    print(f"Frontend synchronized to {STATIC}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
