from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import uuid
from pathlib import Path

import job_store
from blueprints import system as system_routes


def _set_owner(client, owner_id: str) -> None:
    with client.session_transaction() as session:
        session["owner_id"] = owner_id
        session.permanent = True


def _insert_job(owner_id: str, *, status: str = "completed") -> tuple[str, Path]:
    job_id = uuid.uuid4().hex
    job_dir = job_store.JOB_ROOT / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    input_path = job_dir / "input.pdf"
    output_path = job_dir / "output.pdf"
    input_path.write_bytes(b"%PDF-1.4\n%%EOF")
    output_path.write_bytes(b"%PDF-1.4\n%%EOF")
    with sqlite3.connect(str(job_store.DB_PATH)) as connection:
        connection.execute(
            """
            INSERT INTO jobs (
                id, owner_id, operation, status, progress, message, original_name,
                output_name, input_path, output_path, params_json, created_at,
                finished_at, output_mime, result_json
            ) VALUES (?, ?, 'repair', ?, 100, 'done', 'input.pdf', 'output.pdf',
                      ?, ?, '{}', ?, ?, 'application/pdf', '{}')
            """,
            (
                job_id,
                owner_id,
                status,
                str(input_path),
                str(output_path),
                job_store.utc_now(),
                job_store.utc_now(),
            ),
        )
    return job_id, output_path


def test_anonymous_sessions_only_see_their_own_jobs(client):
    first_owner = "a" * 64
    second_owner = "b" * 64
    first_job, _ = _insert_job(first_owner)
    second_job, _ = _insert_job(second_owner)

    first_client = client.application.test_client()
    second_client = client.application.test_client()
    _set_owner(first_client, first_owner)
    _set_owner(second_client, second_owner)

    first_jobs = first_client.get("/api/v1/jobs").get_json()["jobs"]
    second_jobs = second_client.get("/api/v1/jobs").get_json()["jobs"]
    assert {item["id"] for item in first_jobs} == {first_job}
    assert {item["id"] for item in second_jobs} == {second_job}

    assert first_client.get(f"/api/v1/jobs/{second_job}").status_code == 404
    assert first_client.get(f"/api/v1/jobs/{second_job}/download").status_code == 404
    assert first_client.post(f"/api/v1/jobs/{second_job}/cancel").status_code == 404
    assert first_client.delete(f"/api/v1/jobs/{second_job}").status_code == 404


def test_api_assigns_signed_http_only_owner_cookie(client):
    response = client.get("/api/v1/jobs/capabilities")
    assert response.status_code == 200
    cookie = response.headers.get("Set-Cookie", "")
    assert "fantasycube_session=" in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=Lax" in cookie


def test_regular_api_token_is_not_an_admin_token(client, monkeypatch, tmp_path):
    db_path = tmp_path / "messages.sqlite3"
    monkeypatch.setattr(system_routes, "DB_PATH", db_path)
    system_routes._init_message_db()
    with sqlite3.connect(str(db_path)) as connection:
        message_id = connection.execute(
            "INSERT INTO messages (nickname, content) VALUES ('tester', 'hello')"
        ).lastrowid

    user_token = "u" * 32
    admin_token = "a" * 32
    monkeypatch.setenv("FANTASYCUBE_API_TOKEN", user_token)
    monkeypatch.setenv("FANTASYCUBE_ADMIN_TOKEN", admin_token)
    monkeypatch.setenv("FANTASYCUBE_REQUIRE_AUTH", "1")

    denied = client.delete(
        f"/api/messages/{message_id}",
        headers={"Authorization": f"Bearer {user_token}"},
    )
    assert denied.status_code == 403

    allowed = client.delete(
        f"/api/messages/{message_id}",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert allowed.status_code == 200


def test_message_deletion_is_disabled_without_an_admin_token(client, monkeypatch):
    monkeypatch.delenv("FANTASYCUBE_ADMIN_TOKEN", raising=False)
    response = client.delete(
        "/api/messages/999999",
        environ_overrides={"REMOTE_ADDR": "127.0.0.1"},
    )
    assert response.status_code == 403
    assert "disabled" in response.get_json()["error"]


def test_public_mode_requires_explicit_session_secret(tmp_path):
    env = os.environ.copy()
    env.update(
        {
            "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "app"),
            "FANTASYCUBE_DATA_DIR": str(tmp_path / "data"),
            "FANTASYCUBE_JOB_ROOT": str(tmp_path / "jobs"),
            "FANTASYCUBE_JOB_DB": str(tmp_path / "jobs.sqlite3"),
            "FANTASYCUBE_MESSAGE_DB": str(tmp_path / "messages.sqlite3"),
            "FANTASYCUBE_HOST": "127.0.0.1",
            "FANTASYCUBE_PUBLIC_MODE": "1",
            "FANTASYCUBE_API_TOKEN": "t" * 32,
        }
    )
    env.pop("FANTASYCUBE_SESSION_SECRET", None)
    result = subprocess.run(
        [sys.executable, "-c", "import server"],
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )
    assert result.returncode != 0
    assert "FANTASYCUBE_SESSION_SECRET" in result.stderr


def test_privacy_terms_and_dynamic_docs_are_published(client):
    privacy = client.get("/privacy")
    terms = client.get("/terms")
    assert privacy.status_code == 200
    assert terms.status_code == 200
    assert "文件会通过 HTTPS 上传" in privacy.get_data(as_text=True)
    assert "使用条款" in terms.get_data(as_text=True)

    docs = client.get("/api/docs", base_url="https://fantasycube.top")
    assert docs.status_code == 200
    body = docs.get_data(as_text=True)
    assert "https://fantasycube.top" in body
    assert "http://localhost:8082" not in body


def _import_server_with_env(tmp_path, **overrides):
    env = os.environ.copy()
    env.update(
        {
            "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "app"),
            "FANTASYCUBE_DATA_DIR": str(tmp_path / "data"),
            "FANTASYCUBE_JOB_ROOT": str(tmp_path / "jobs"),
            "FANTASYCUBE_JOB_DB": str(tmp_path / "jobs.sqlite3"),
            "FANTASYCUBE_MESSAGE_DB": str(tmp_path / "messages.sqlite3"),
            "FANTASYCUBE_HOST": "127.0.0.1",
            "FANTASYCUBE_DISABLE_RATE_LIMIT": "1",
        }
    )
    env.update(overrides)
    return subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import json, server; "
                "print(json.dumps({"
                "'secure': server.app.config['SESSION_COOKIE_SECURE'], "
                "'same_site': server.app.config['SESSION_COOKIE_SAMESITE']}))"
            ),
        ],
        env=env,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )


def test_public_mode_enables_secure_cookie_by_default(tmp_path):
    result = _import_server_with_env(
        tmp_path,
        FANTASYCUBE_PUBLIC_MODE="1",
        FANTASYCUBE_API_TOKEN="u" * 32,
        FANTASYCUBE_ADMIN_TOKEN="a" * 32,
        FANTASYCUBE_SESSION_SECRET="s" * 48,
    )
    assert result.returncode == 0, result.stderr
    assert '"secure": true' in result.stdout.lower()
    assert '"same_site": "lax"' in result.stdout.lower()


def test_admin_token_must_be_strong_and_distinct(tmp_path):
    weak = _import_server_with_env(
        tmp_path,
        FANTASYCUBE_API_TOKEN="u" * 32,
        FANTASYCUBE_ADMIN_TOKEN="short",
    )
    assert weak.returncode != 0
    assert "FANTASYCUBE_ADMIN_TOKEN" in weak.stderr

    same = _import_server_with_env(
        tmp_path,
        FANTASYCUBE_API_TOKEN="x" * 32,
        FANTASYCUBE_ADMIN_TOKEN="x" * 32,
    )
    assert same.returncode != 0
    assert "must be different" in same.stderr
