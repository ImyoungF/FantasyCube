from __future__ import annotations

import io
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from flask import Flask, request
from werkzeug.datastructures import FileStorage

import job_store
from job_worker import public_job_error
from utils import rate_limit_middleware


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def test_default_job_root_is_private_and_persistent(tmp_path):
    """Verify the job root is a dedicated, persistent directory, not dumped
    directly into a system temp or project source location."""
    app_dir = Path(__file__).resolve().parents[1] / "app"
    env = os.environ.copy()
    env.update(
        {
            "PYTHONPATH": str(app_dir),
            "FANTASYCUBE_DATA_DIR": str(tmp_path / "data"),
            "FANTASYCUBE_JOB_DB": str(tmp_path / "data" / "jobs.sqlite3"),
            "FANTASYCUBE_MESSAGE_DB": str(tmp_path / "data" / "messages.sqlite3"),
            "FANTASYCUBE_HOST": "127.0.0.1",
        }
    )
    env.pop("FANTASYCUBE_JOB_ROOT", None)
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import json, os, stat, job_store; "
                "root = str(job_store.JOB_ROOT); "
                "print(json.dumps({'root': root, "
                "'root_mode': stat.S_IMODE(job_store.JOB_ROOT.stat().st_mode) if os.name == 'posix' else 0, "
                "'db_mode': stat.S_IMODE(job_store.DB_PATH.stat().st_mode) if os.name == 'posix' else 0}))"
            ),
        ],
        cwd=app_dir,
        env=env,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    import json

    payload = json.loads(result.stdout.strip())
    actual_root = Path(payload["root"])
    expected_root = tmp_path / "data" / "jobs"
    assert actual_root == expected_root

    # Must live under the configured data directory
    data_dir = tmp_path / "data"
    assert data_dir in actual_root.parents or actual_root == data_dir

    # Must NOT be exactly a well-known temporary root
    temp_roots = {Path(tempfile.gettempdir()), Path("/tmp"), Path("/var/tmp")}
    assert actual_root not in temp_roots, "job root must not be a raw temp directory"

    # Must not fall inside the project source tree
    project_root = Path(__file__).resolve().parents[1]
    assert project_root not in actual_root.parents, "job root must not live under project source"

    # Must be a meaningful subdirectory (not right at the filesystem root)
    assert len(actual_root.parents) >= 2, "job root must be at least two levels deep"

    # POSIX: owner-only permissions
    if os.name == "posix":
        assert payload["root_mode"] & 0o077 == 0
        assert payload["db_mode"] & 0o077 == 0


def test_saved_job_upload_is_private(tmp_path):
    """Verify uploaded files are stored under the configured job root with
    proper file-level isolation."""
    destination = tmp_path / "private" / "input.pdf"
    upload = FileStorage(stream=io.BytesIO(b"%PDF-1.4\n%%EOF"), filename="input.pdf")
    job_store._save_upload(upload, destination, require_pdf=True)

    assert destination.is_file()

    # Must live under the configured root
    assert tmp_path in destination.parents

    # Resolved path remains under the intended root
    resolved = destination.resolve()
    assert tmp_path.resolve() in resolved.parents

    # POSIX: owner-only file permissions
    if os.name == "posix":
        assert stat.S_IMODE(destination.stat().st_mode) == 0o600

    # Cleanup: parent directory can be pruned
    parent = destination.parent
    assert parent.is_dir()
    shutil.rmtree(str(parent), ignore_errors=True)
    assert not destination.exists()


def test_capacity_rejects_full_queue(monkeypatch):
    monkeypatch.setattr(job_store, "MAX_PENDING_JOBS", 0)
    with pytest.raises(ValueError, match="队列已满"):
        job_store._ensure_job_capacity(0)


def test_prune_job_history_bounds_terminal_records(tmp_path, monkeypatch):
    db = tmp_path / "jobs.sqlite3"
    root = tmp_path / "jobs"
    monkeypatch.setattr(job_store, "DB_PATH", db)
    monkeypatch.setattr(job_store, "JOB_ROOT", root)
    monkeypatch.setattr(job_store, "JOB_HISTORY_LIMIT", 1)
    monkeypatch.setattr(job_store, "JOB_RECORD_RETENTION_DAYS", 365)
    job_store._secure_mkdir(root)
    job_store.init_job_db()

    now = datetime.now(timezone.utc)
    with job_store._connect() as conn:
        for index in range(3):
            job_id = f"{index + 1:032x}"
            folder = root / job_id
            job_store._secure_mkdir(folder)
            created = (now - timedelta(minutes=index)).isoformat(timespec="seconds")
            conn.execute(
                """
                INSERT INTO jobs (
                    id, operation, status, progress, message, original_name,
                    input_path, params_json, created_at, finished_at
                ) VALUES (?, 'repair', 'completed', 100, 'done', 'x.pdf', ?, '{}', ?, ?)
                """,
                (job_id, str(folder / "input.pdf"), created, created),
            )

    assert job_store.prune_job_history() == 2
    with job_store._connect() as conn:
        remaining = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    assert remaining == 1


def test_worker_errors_do_not_expose_internal_paths():
    code, message = public_job_error(RuntimeError("converter failed at /home/user/private/input.pdf"))
    assert code == "ENGINE_FAILED"
    assert "/home/user" not in message
    assert "converter failed" not in message


def test_rate_limiter_does_not_parse_multipart_body(monkeypatch):
    app = Flask(__name__)
    limiter = rate_limit_middleware()

    def explode(_self):
        raise AssertionError("request.files must not be accessed by rate limiting")

    request_type = app.request_class
    monkeypatch.setattr(request_type, "files", property(explode))
    with app.test_request_context(
        "/api/v1/general/merge-pdfs",
        method="POST",
        data=b"not-a-real-multipart-body",
        content_type="multipart/form-data; boundary=test",
    ):
        assert request.path.endswith("merge-pdfs")
        assert limiter() is None


def test_preview_pages_supports_bounded_pagination(client, text_pdf_bytes):
    response = client.post(
        "/api/v1/general/preview-all-pages",
        data={
            "fileInput": (io.BytesIO(text_pdf_bytes), "sample.pdf"),
            "dpi": "82",
            "start": "1",
            "limit": "1",
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["total"] == 2
    assert [page["page"] for page in payload["pages"]] == [2]
    assert payload["next_start"] is None


def test_pdf_to_images_streams_a_valid_zip(client, text_pdf_bytes):
    import zipfile

    response = client.post(
        "/api/v1/convert/pdf/img",
        data={
            "fileInput": (io.BytesIO(text_pdf_bytes), "sample.pdf"),
            "dpi": "72",
            "imageFormat": "png",
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    assert response.mimetype == "application/zip"
    with zipfile.ZipFile(io.BytesIO(response.data)) as archive:
        assert archive.testzip() is None
        assert archive.namelist() == ["page_1.png", "page_2.png"]


def test_extract_images_empty_archive_returns_404(client, text_pdf_bytes):
    response = client.post(
        "/api/v1/misc/extract-images",
        data={"fileInput": (io.BytesIO(text_pdf_bytes), "sample.pdf")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 404
    assert response.get_json()["error"] == "no images found"
