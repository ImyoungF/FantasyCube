"""Run release gates and verify deterministic source packaging."""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def run(
    command: list[str],
    *,
    env: dict[str, str] | None = None,
    cwd: Path = ROOT,
) -> None:
    print("+", " ".join(command), flush=True)
    subprocess.run(command, cwd=cwd, env=env, check=True)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--install-frontend", action="store_true")
    parser.add_argument("--docker", action="store_true", help="also run docker build when Docker is available")
    parser.add_argument(
        "--online-audit",
        action="store_true",
        help="run npm audit (requires registry/network access)",
    )
    args = parser.parse_args()

    run([sys.executable, "-m", "compileall", "-q", "app", "tests", "scripts", "package_review.py"])
    frontend_command = [sys.executable, "scripts/build_frontend.py"]
    if args.install_frontend:
        frontend_command.append("--install")
    run(frontend_command)
    # Run tests after syncing the production frontend so static-asset tests
    # validate the exact files that will be packaged and served.
    run([sys.executable, "-m", "pytest", "-q"])
    if shutil.which("ruff"):
        run(["ruff", "check", "app", "tests", "scripts", "package_review.py"])
    if shutil.which("bandit"):
        # Medium/high findings fail the gate; low findings remain review notes.
        run(["bandit", "-q", "-ll", "-r", "app", "-x", "app/static"])
    if shutil.which("bash"):
        run(["bash", "-n", "deploy/deploy.sh"])
    if args.online_audit:
        run(["npm", "audit", "--audit-level=high"], cwd=ROOT / "pdf-toolbox-pro")
    run([sys.executable, "scripts/smoke_test.py"])

    env = os.environ.copy()
    env["SOURCE_DATE_EPOCH"] = env.get("SOURCE_DATE_EPOCH", "1700000000")
    with tempfile.TemporaryDirectory(prefix="fantasycube-release-") as temporary:
        temp = Path(temporary)
        first = temp / "first.zip"
        second = temp / "second.zip"
        manifest = temp / "manifest.txt"
        run([sys.executable, "package_review.py", "--output", str(first), "--manifest", str(manifest)], env=env)
        run([sys.executable, "package_review.py", "--output", str(second), "--manifest", str(manifest)], env=env)
        if digest(first) != digest(second):
            raise RuntimeError("release package is not reproducible")
        run([sys.executable, "package_review.py", "--verify", str(first)], env=env)
        print(f"Reproducible package SHA-256: {digest(first)}")

    if args.docker:
        if not shutil.which("docker"):
            raise RuntimeError("Docker is not installed")
        run(["docker", "build", "-t", "fantasycube:verify", "."])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
