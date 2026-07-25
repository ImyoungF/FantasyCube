"""Create and verify a deterministic FantasyCube source package."""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import hmac
import os
from pathlib import Path
import stat
import zipfile

VERSION = "1.0.0"
PACKAGE_DIR = f"FantasyCube-{VERSION}"
ZIP_EPOCH_MIN = 315532800  # 1980-01-01, the earliest timestamp supported by ZIP.

EXCLUDE_DIR_NAMES = {
    ".secrets",
    ".git",
    ".mypy_cache",
    ".pytest_cache",
    ".ruff_cache",
    ".venv",
    "__pycache__",
    "build",
    "dist",
    "htmlcov",
    "integration",
    "instance",
    "logs",
    "node_modules",
    "outputs",
    "runtime",
    "temp",
    "tmp",
    "uploads",
    "venv",
    "worker_logs",
}
EXCLUDE_PATH_PREFIXES = {
    ("app", "jobs"),
    ("app", "runtime"),
    ("app", "uploads"),
}
EXCLUDE_EXTS = {
    ".db",
    ".key",
    ".log",
    ".p12",
    ".pem",
    ".pfx",
    ".pid",
    ".pyc",
    ".pyo",
    ".sqlite",
    ".sqlite3",
}
EXCLUDE_NAMES = {
    ".coverage",
    ".env",
    "credentials",
    "emoji_check.txt",
    "fantasycube.pid",
    "id_rsa",
    "id_rsa.pub",
    "secrets",
    "SOURCE_PACKAGE_MANIFEST.txt",
}


def _is_excluded_path(relative: Path) -> bool:
    parts = relative.parts
    if any(tuple(parts[: len(prefix)]) == prefix for prefix in EXCLUDE_PATH_PREFIXES):
        return True
    return any(
        part in EXCLUDE_DIR_NAMES
        or part.startswith(".env")
        or part.startswith(".venv")
        for part in parts[:-1]
    )


def should_include(path: Path, root: Path, output: Path, manifest_path: Path) -> bool:
    """Return whether *path* is safe and useful to include in the package."""
    if path == output or path == manifest_path or not path.is_file():
        return False
    relative = path.relative_to(root)
    if _is_excluded_path(relative):
        return False
    if path.name in EXCLUDE_NAMES or path.name.startswith(".env"):
        return False
    if path.suffix.lower() in EXCLUDE_EXTS or path.suffix.lower() == ".zip":
        return False
    return True


def collect_files(root: Path, output: Path, manifest_path: Path) -> list[Path]:
    """Collect package files in deterministic path order."""
    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        base = Path(dirpath)
        relative_base = base.relative_to(root)
        kept_dirs: list[str] = []
        for directory in sorted(dirnames):
            relative = relative_base / directory
            if directory in EXCLUDE_DIR_NAMES:
                continue
            if directory.startswith(".env") or directory.startswith(".venv"):
                continue
            if any(tuple(relative.parts[: len(prefix)]) == prefix for prefix in EXCLUDE_PATH_PREFIXES):
                continue
            kept_dirs.append(directory)
        dirnames[:] = kept_dirs
        for filename in sorted(filenames):
            candidate = base / filename
            if should_include(candidate, root, output, manifest_path):
                files.append(candidate)
    return sorted(files, key=lambda item: item.relative_to(root).as_posix())


def _source_date_epoch() -> int:
    raw = os.environ.get("SOURCE_DATE_EPOCH", str(ZIP_EPOCH_MIN)).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError("SOURCE_DATE_EPOCH must be an integer Unix timestamp") from exc
    return max(ZIP_EPOCH_MIN, value)


def _zip_datetime(epoch: int) -> tuple[int, int, int, int, int, int]:
    timestamp = dt.datetime.fromtimestamp(epoch, tz=dt.UTC)
    # ZIP timestamps have a two-second resolution.
    return (
        timestamp.year,
        timestamp.month,
        timestamp.day,
        timestamp.hour,
        timestamp.minute,
        timestamp.second - (timestamp.second % 2),
    )


def _mode_for(path: Path) -> int:
    """Return a fixed archive mode independent of the source filesystem."""
    return 0o755 if path.suffix.lower() == ".sh" else 0o644


def _zip_info(name: str, epoch: int, mode: int = 0o644) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(name, date_time=_zip_datetime(epoch))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | mode) << 16
    info.flag_bits |= 0x800  # UTF-8 filenames.
    return info


def _file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(root: Path, files: list[Path], epoch: int) -> str:
    created = dt.datetime.fromtimestamp(epoch, tz=dt.UTC).replace(microsecond=0).isoformat()
    lines = [
        f"FantasyCube version: {VERSION}",
        "Package type: Hardened reproducible source package",
        f"SOURCE_DATE_EPOCH: {epoch}",
        f"Created: {created}",
        f"Files: {len(files)}",
        "",
        "SHA256  PATH",
    ]
    for path in files:
        relative = path.relative_to(root).as_posix()
        lines.append(f"{_file_digest(path)}  {relative}")
    lines.append("")
    return "\n".join(lines)


def build_package(root: Path, output: Path, manifest_path: Path) -> tuple[int, str]:
    """Build a deterministic source ZIP and return file count and SHA-256."""
    root = root.resolve()
    output = output.resolve()
    manifest_path = manifest_path.resolve()
    if not (root / "app" / "server.py").is_file():
        raise FileNotFoundError(f"FantasyCube source root not found: {root}")

    output.parent.mkdir(parents=True, exist_ok=True)
    files = collect_files(root, output, manifest_path)
    epoch = _source_date_epoch()
    manifest_text = build_manifest(root, files, epoch)
    manifest_path.write_text(manifest_text, encoding="utf-8", newline="\n")

    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.unlink(missing_ok=True)
    try:
        with zipfile.ZipFile(temporary, "w", allowZip64=True, compresslevel=9) as archive:
            manifest_name = f"{PACKAGE_DIR}/SOURCE_PACKAGE_MANIFEST.txt"
            archive.writestr(_zip_info(manifest_name, epoch), manifest_text.encode("utf-8"))
            for source in files:
                relative = source.relative_to(root).as_posix()
                archive.writestr(
                    _zip_info(f"{PACKAGE_DIR}/{relative}", epoch, _mode_for(source)),
                    source.read_bytes(),
                )
        verify_package(temporary)
        temporary.replace(output)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise

    digest = _file_digest(output)
    return len(files), digest


def verify_package(path: Path) -> None:
    """Reject malformed, unsafe, or incomplete release archives."""
    path = path.resolve()
    with zipfile.ZipFile(path) as archive:
        bad = archive.testzip()
        if bad:
            raise ValueError(f"CRC check failed for {bad}")
        names = archive.namelist()
        manifest_name = f"{PACKAGE_DIR}/SOURCE_PACKAGE_MANIFEST.txt"
        required = {
            manifest_name,
            f"{PACKAGE_DIR}/app/server.py",
            f"{PACKAGE_DIR}/pdf-toolbox-pro/src/data/tools.js",
            f"{PACKAGE_DIR}/pdf-toolbox-pro/src/data/icons.jsx",
        }
        missing = sorted(required.difference(names))
        if missing:
            raise ValueError(f"release archive is missing required files: {', '.join(missing)}")
        for name in names:
            normalized = Path(name.replace("\\", "/"))
            if normalized.is_absolute() or ".." in normalized.parts:
                raise ValueError(f"unsafe archive member: {name}")

        manifest = archive.read(manifest_name).decode("utf-8")
        expected: dict[str, str] = {}
        for line in manifest.splitlines():
            if len(line) > 66 and line[64:66] == "  ":
                digest, relative = line[:64], line[66:]
                if all(character in "0123456789abcdef" for character in digest):
                    expected[relative] = digest
        for relative, digest in expected.items():
            member = f"{PACKAGE_DIR}/{relative}"
            if member not in names:
                raise ValueError(f"manifest entry is missing from archive: {relative}")
            actual = hashlib.sha256(archive.read(member)).hexdigest()
            if not hmac.compare_digest(actual, digest):
                raise ValueError(f"manifest digest mismatch: {relative}")


def parse_args() -> argparse.Namespace:
    script_root = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=script_root)
    parser.add_argument(
        "--output",
        type=Path,
        default=script_root.parent / f"{PACKAGE_DIR}-hardened.zip",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=script_root / "SOURCE_PACKAGE_MANIFEST.txt",
    )
    parser.add_argument("--verify", type=Path, help="verify an existing package and exit")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.verify:
        verify_package(args.verify)
        print(f"Verified: {args.verify.resolve()}")
        return 0
    count, digest = build_package(args.root, args.output, args.manifest)
    size_mb = args.output.stat().st_size / (1024 * 1024)
    print(f"ZIP: {args.output.resolve()}")
    print(f"Size: {size_mb:.1f} MB")
    print(f"SHA-256: {digest}")
    print(f"Files: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
