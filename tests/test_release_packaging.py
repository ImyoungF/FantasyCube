from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

import package_review


def _minimal_source(root: Path) -> None:
    files = {
        "app/server.py": "print('ok')\n",
        "pdf-toolbox-pro/src/data/tools.js": "export const TOOLS = [];\n",
        "pdf-toolbox-pro/src/data/icons.jsx": "export const icons = {};\n",
        "pdf-toolbox-pro/src/main.jsx": "export {};\n",
        "deploy/deploy.sh": "#!/usr/bin/env bash\necho ok\n",
    }
    for relative, content in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")


def test_package_is_deterministic_and_contains_frontend_data(tmp_path, monkeypatch):
    root = tmp_path / "source"
    _minimal_source(root)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    first = tmp_path / "first.zip"
    second = tmp_path / "second.zip"
    manifest = root / "SOURCE_PACKAGE_MANIFEST.txt"

    package_review.build_package(root, first, manifest)
    package_review.build_package(root, second, manifest)

    assert hashlib.sha256(first.read_bytes()).digest() == hashlib.sha256(second.read_bytes()).digest()
    package_review.verify_package(first)
    with zipfile.ZipFile(first) as archive:
        names = set(archive.namelist())
        prefix = f"{package_review.PACKAGE_DIR}/"
        assert prefix + "pdf-toolbox-pro/src/data/tools.js" in names
        assert prefix + "pdf-toolbox-pro/src/data/icons.jsx" in names
        manifest_text = archive.read(prefix + "SOURCE_PACKAGE_MANIFEST.txt").decode("utf-8")
        assert "SHA256  PATH" in manifest_text


def test_package_permissions_do_not_depend_on_source_mode(tmp_path, monkeypatch):
    root = tmp_path / "source"
    _minimal_source(root)
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1700000000")
    script = root / "deploy" / "deploy.sh"
    first = tmp_path / "first.zip"
    second = tmp_path / "second.zip"
    manifest = root / "SOURCE_PACKAGE_MANIFEST.txt"

    script.chmod(0o644)
    package_review.build_package(root, first, manifest)
    script.chmod(0o755)
    package_review.build_package(root, second, manifest)

    assert hashlib.sha256(first.read_bytes()).digest() == hashlib.sha256(second.read_bytes()).digest()
    with zipfile.ZipFile(first) as archive:
        prefix = f"{package_review.PACKAGE_DIR}/"
        script_mode = (archive.getinfo(prefix + "deploy/deploy.sh").external_attr >> 16) & 0o777
        python_mode = (archive.getinfo(prefix + "app/server.py").external_attr >> 16) & 0o777
    assert script_mode == 0o755
    assert python_mode == 0o644
