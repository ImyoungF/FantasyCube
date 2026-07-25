from __future__ import annotations

from admin_auth import set_admin_password


def _login(client):
    set_admin_password("test-admin", "test-admin-password")
    response = client.post("/api/v1/admin/auth/login", json={"username": "test-admin", "password": "test-admin-password"})
    assert response.status_code == 200
    return response.get_json()


def test_admin_requires_login_and_never_exposes_download_routes(client):
    assert client.get("/api/v1/admin/overview").status_code == 401
    assert client.get("/api/v1/admin/jobs").status_code == 401
    assert client.get("/api/v1/admin/jobs/example/download").status_code == 404
    assert client.get("/api/v1/admin/maintenance/status").status_code == 401


def test_admin_login_session_csrf_and_audit_log(client):
    session = _login(client)
    assert session["authenticated"] is True
    assert session["username"] == "test-admin"
    overview = client.get("/api/v1/admin/overview")
    assert overview.status_code == 200
    assert {"jobs_total", "jobs_by_status", "active_jobs", "disk", "capabilities"} <= set(overview.get_json())

    assert client.post("/api/v1/admin/auth/logout").status_code == 403
    logged_out = client.post("/api/v1/admin/auth/logout", headers={"X-FantasyCube-Admin-CSRF": session["csrf"]})
    assert logged_out.status_code == 200

    events = client.get("/api/v1/admin/audit")
    assert events.status_code == 401


def test_admin_rejects_wrong_password(client):
    set_admin_password("test-admin", "test-admin-password")
    response = client.post("/api/v1/admin/auth/login", json={"username": "test-admin", "password": "incorrect"})
    assert response.status_code == 401


def test_maintenance_actions_require_preview_confirmation_and_are_audited(client):
    session = _login(client)
    headers = {"X-FantasyCube-Admin-CSRF": session["csrf"]}

    status = client.get("/api/v1/admin/maintenance/status")
    assert status.status_code == 200
    assert {"disk", "jobs", "capabilities", "risks"} <= set(status.get_json())

    assert client.post("/api/v1/admin/maintenance/analyze").status_code == 403
    analysis = client.post("/api/v1/admin/maintenance/analyze", headers=headers)
    assert analysis.status_code == 200
    assert analysis.get_json()["source"] == "local_rules"

    preview = client.post(
        "/api/v1/admin/maintenance/actions/cleanup_terminal/preview",
        json={"retention_days": 7},
        headers=headers,
    )
    assert preview.status_code == 200
    data = preview.get_json()
    assert data["expires_in"] == 300
    assert data["plan"]["action"] == "cleanup_terminal"

    denied = client.post("/api/v1/admin/maintenance/actions/cleanup_terminal/execute", json={}, headers=headers)
    assert denied.status_code == 409
    executed = client.post(
        "/api/v1/admin/maintenance/actions/cleanup_terminal/execute",
        json={"confirmation_token": data["confirmation_token"]},
        headers=headers,
    )
    assert executed.status_code == 200
    assert executed.get_json()["requested"] == data["plan"]["count"]

    replay = client.post(
        "/api/v1/admin/maintenance/actions/cleanup_terminal/execute",
        json={"confirmation_token": data["confirmation_token"]},
        headers=headers,
    )
    assert replay.status_code == 409
