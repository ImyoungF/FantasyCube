from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path


def _post_pdf(client, path: str, payload: bytes, **fields):
    data = {key: value for key, value in fields.items()}
    data["fileInput"] = (io.BytesIO(payload), "sample.pdf")
    return client.post(path, data=data, content_type="multipart/form-data")


def test_every_json_error_has_request_id(client):
    response = client.post("/api/messages", data="{", content_type="application/json")
    assert response.status_code == 400
    payload = response.get_json()
    assert payload["error"] == "JSON object required"
    assert payload["request_id"] == response.headers["X-Request-Id"]
    assert len(payload["request_id"]) == 32


def test_valid_request_id_is_echoed_and_invalid_one_is_replaced(client):
    supplied = "client-request_1234"
    response = client.get("/health", headers={"X-Request-Id": supplied})
    assert response.headers["X-Request-Id"] == supplied

    response = client.get("/api/missing", headers={"X-Request-Id": "bad id!"})
    generated = response.headers["X-Request-Id"]
    assert generated != "bad id!"
    assert len(generated) == 32
    assert response.get_json()["request_id"] == generated


def test_api_bearer_auth_and_public_health(client, monkeypatch):
    token = "a" * 32
    monkeypatch.setenv("FANTASYCUBE_API_TOKEN", token)
    monkeypatch.setenv("FANTASYCUBE_REQUIRE_AUTH", "1")

    assert client.get("/api/v1/health").status_code == 200
    denied = client.get("/api/v1/jobs/capabilities")
    assert denied.status_code == 401
    assert denied.get_json()["request_id"] == denied.headers["X-Request-Id"]
    assert client.get(
        "/api/v1/jobs/capabilities",
        headers={"Authorization": f"Bearer {token}"},
    ).status_code == 200
    assert client.get(
        "/api/v1/jobs/capabilities",
        headers={"X-FantasyCube-Token": token},
    ).status_code == 200


def test_cross_origin_state_change_is_rejected(client, text_pdf_bytes):
    response = _post_pdf(
        client,
        "/api/v1/general/merge-pdfs",
        text_pdf_bytes,
    )
    assert response.status_code == 200

    response = client.post(
        "/api/v1/general/merge-pdfs",
        data={"fileInput": (io.BytesIO(text_pdf_bytes), "sample.pdf")},
        content_type="multipart/form-data",
        headers={"Origin": "https://attacker.invalid"},
    )
    assert response.status_code == 403


def test_non_loopback_import_requires_strong_token(tmp_path):
    app_dir = Path(__file__).resolve().parents[1] / "app"
    base_env = os.environ.copy()
    base_env.update({
        "PYTHONPATH": str(app_dir),
        "FANTASYCUBE_HOST": "0.0.0.0",
        "FANTASYCUBE_DATA_DIR": str(tmp_path / "data"),
        "FANTASYCUBE_JOB_ROOT": str(tmp_path / "jobs"),
        "FANTASYCUBE_JOB_DB": str(tmp_path / "data" / "jobs.sqlite3"),
        "FANTASYCUBE_MESSAGE_DB": str(tmp_path / "data" / "messages.sqlite3"),
    })
    for name in ("FANTASYCUBE_API_TOKEN", "FANTASYCUBE_REQUIRE_AUTH"):
        base_env.pop(name, None)

    denied = subprocess.run(
        [sys.executable, "-c", "import server"],
        cwd=app_dir,
        env=base_env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert denied.returncode != 0
    assert "Non-loopback binding requires" in denied.stderr

    allowed_env = dict(base_env)
    allowed_env["FANTASYCUBE_API_TOKEN"] = "b" * 32
    allowed = subprocess.run(
        [sys.executable, "-c", "import server"],
        cwd=app_dir,
        env=allowed_env,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert allowed.returncode == 0, allowed.stderr


def test_office_zip_traversal_and_wrong_structure_are_rejected(client):
    traversal = io.BytesIO()
    with zipfile.ZipFile(traversal, "w") as archive:
        archive.writestr("[Content_Types].xml", "x")
        archive.writestr("word/document.xml", "x")
        archive.writestr("../escape.txt", "x")
    response = client.post(
        "/api/v1/jobs/office-convert",
        data={"fileInput": (io.BytesIO(traversal.getvalue()), "unsafe.docx")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    assert "unsafe archive path" in response.get_json()["error"]

    wrong = io.BytesIO()
    with zipfile.ZipFile(wrong, "w") as archive:
        archive.writestr("[Content_Types].xml", "x")
        archive.writestr("xl/workbook.xml", "x")
    response = client.post(
        "/api/v1/jobs/office-convert",
        data={"fileInput": (io.BytesIO(wrong.getvalue()), "wrong.docx")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400
    assert "structure" in response.get_json()["error"]


def test_removed_workflow_endpoints_are_rejected(client):
    response = client.post("/api/v1/jobs/workflow")
    assert response.status_code == 405

    response = client.post("/api/v1/jobs", data={"operation": "workflow"})
    assert response.status_code == 400
    assert response.get_json()["error"] == "unsupported operation"


def test_page_plan_limits_return_400(client, text_pdf_bytes):
    plan = [{"source": 0, "page": 0}] * 5001
    response = _post_pdf(
        client,
        "/api/v1/jobs/page-edit",
        text_pdf_bytes,
        plan=json.dumps(plan),
    )
    assert response.status_code == 400
    assert "at most 5000" in response.get_json()["error"]
