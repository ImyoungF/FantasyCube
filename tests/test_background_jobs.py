from __future__ import annotations

import io
import importlib.util
import shutil
import time

import fitz
import pytest


def submit(client, operation, pdf_bytes, **fields):
    data = {key: str(value).lower() if isinstance(value, bool) else str(value) for key, value in fields.items()}
    data["fileInput"] = (io.BytesIO(pdf_bytes), "fixture.pdf")
    response = client.post(f"/api/v1/jobs/{operation}", data=data, content_type="multipart/form-data")
    assert response.status_code == 202, response.get_data(as_text=True)
    return response.get_json()


def wait_for_terminal(client, job_id, timeout=45):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        response = client.get(f"/api/v1/jobs/{job_id}")
        assert response.status_code == 200
        last = response.get_json()
        if last["status"] in {"completed", "failed", "cancelled", "expired"}:
            return last
        time.sleep(0.25)
    pytest.fail(f"job did not finish: {last}")


def cleanup_job(client, job_id):
    client.delete(f"/api/v1/jobs/{job_id}")


def test_health_reports_background_jobs(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.get_json()["version"] == "1.0.0"
    assert response.get_json()["background_jobs"] is True


def test_repair_job_end_to_end(client, text_pdf_bytes):
    job = submit(client, "repair", text_pdf_bytes, linearize=True)
    try:
        finished = wait_for_terminal(client, job["id"])
        assert finished["status"] == "completed", finished
        assert finished["progress"] == 100
        download = client.get(f"/api/v1/jobs/{job['id']}/download")
        assert download.status_code == 200
        doc = fitz.open(stream=download.data, filetype="pdf")
        try:
            assert doc.page_count == 2
        finally:
            doc.close()
    finally:
        cleanup_job(client, job["id"])


def test_job_history_contains_submitted_task(client, text_pdf_bytes):
    job = submit(client, "repair", text_pdf_bytes)
    try:
        response = client.get("/api/v1/jobs?limit=10")
        assert response.status_code == 200
        ids = {item["id"] for item in response.get_json()["jobs"]}
        assert job["id"] in ids
    finally:
        client.post(f"/api/v1/jobs/{job['id']}/cancel")
        cleanup_job(client, job["id"])


def test_invalid_upload_rejected(client):
    response = client.post(
        "/api/v1/jobs/repair",
        data={"fileInput": (io.BytesIO(b"not a pdf"), "bad.pdf")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400


def test_ocr_job_when_engine_available(client, scanned_pdf_bytes):
    available = shutil.which("tesseract") or importlib.util.find_spec("ocrmypdf")
    if not available:
        pytest.skip("OCR engine is not installed")
    job = submit(
        client,
        "ocr",
        scanned_pdf_bytes,
        languages="eng",
        deskew=False,
        rotatePages=False,
        skipText=True,
        outputType="pdf",
        dpi=200,
    )
    try:
        finished = wait_for_terminal(client, job["id"], timeout=90)
        assert finished["status"] == "completed", finished
        download = client.get(f"/api/v1/jobs/{job['id']}/download")
        assert download.status_code == 200
        doc = fitz.open(stream=download.data, filetype="pdf")
        try:
            assert doc.page_count == 1
            # Recognition quality depends on installed language data; a non-empty text layer is enough here.
            assert doc[0].get_text("text").strip()
        finally:
            doc.close()
    finally:
        cleanup_job(client, job["id"])


def test_generic_job_protocol(client, text_pdf_bytes):
    data = {
        "operation": "repair",
        "linearize": "false",
        "fileInput": (io.BytesIO(text_pdf_bytes), "generic.pdf"),
    }
    response = client.post("/api/v1/jobs", data=data, content_type="multipart/form-data")
    assert response.status_code == 202, response.get_data(as_text=True)
    job = response.get_json()
    try:
        assert job["type"] == "repair"
        finished = wait_for_terminal(client, job["id"])
        assert finished["status"] == "completed", finished
    finally:
        cleanup_job(client, job["id"])


def test_cancel_queued_job_and_retry(client, text_pdf_bytes, monkeypatch):
    import job_store

    real_launch = job_store.launch_job
    monkeypatch.setattr(job_store, "launch_job", lambda _job_id: False)
    job = submit(client, "repair", text_pdf_bytes)
    try:
        cancelled_response = client.post(f"/api/v1/jobs/{job['id']}/cancel")
        assert cancelled_response.status_code == 200
        cancelled = cancelled_response.get_json()
        assert cancelled["status"] == "cancelled"

        monkeypatch.setattr(job_store, "launch_job", real_launch)
        retry_response = client.post(f"/api/v1/jobs/{job['id']}/retry")
        assert retry_response.status_code == 202, retry_response.get_data(as_text=True)
        retried = retry_response.get_json()
        try:
            assert retried["parent_id"] == job["id"]
            assert retried["attempt"] == 2
            finished = wait_for_terminal(client, retried["id"])
            assert finished["status"] == "completed", finished
        finally:
            cleanup_job(client, retried["id"])
    finally:
        monkeypatch.setattr(job_store, "launch_job", real_launch)
        cleanup_job(client, job["id"])


def test_expired_job_files_are_removed(client, text_pdf_bytes, monkeypatch):
    import job_store

    real_launch = job_store.launch_job
    monkeypatch.setattr(job_store, "launch_job", lambda _job_id: False)
    job = submit(client, "repair", text_pdf_bytes)
    try:
        client.post(f"/api/v1/jobs/{job['id']}/cancel")
        internal = job_store.get_job(job["id"], include_paths=True)
        job_dir = __import__("pathlib").Path(internal["input_path"]).parent
        assert job_dir.exists()

        job_store.update_job(
            job["id"],
            expires_at="2000-01-01T00:00:00+00:00",
        )
        job_store.expire_jobs()
        expired = client.get(f"/api/v1/jobs/{job['id']}").get_json()
        assert expired["status"] == "expired"
        assert not job_dir.exists()
        assert expired["download_ready"] is False
    finally:
        monkeypatch.setattr(job_store, "launch_job", real_launch)
        cleanup_job(client, job["id"])


def test_job_claim_is_atomic(client, text_pdf_bytes, monkeypatch):
    import job_store

    real_launch = job_store.launch_job
    monkeypatch.setattr(job_store, "launch_job", lambda _job_id: False)
    job = submit(client, "repair", text_pdf_bytes)
    try:
        assert job_store._claim_job_for_launch(job["id"]) is True
        assert job_store._claim_job_for_launch(job["id"]) is False
        claimed = client.get(f"/api/v1/jobs/{job['id']}").get_json()
        assert claimed["status"] == "launching"
    finally:
        monkeypatch.setattr(job_store, "launch_job", real_launch)
        cleanup_job(client, job["id"])
