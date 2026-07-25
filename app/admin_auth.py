# -*- coding: utf-8 -*-
"""Administrator authentication, audit logging, and guard helpers."""
from __future__ import annotations

import os
import secrets
import sqlite3
import time
from collections import defaultdict, deque
from functools import wraps
from pathlib import Path

from flask import g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from utils import APP_DATA_DIR

ADMIN_DB_PATH = Path(os.environ.get("FANTASYCUBE_ADMIN_DB", str(APP_DATA_DIR / "admin.sqlite3"))).expanduser()
LOGIN_WINDOW_SECONDS = 15 * 60
MAX_LOGIN_ATTEMPTS = 5
_login_attempts: dict[str, deque[float]] = defaultdict(deque)


def _connect() -> sqlite3.Connection:
    connection = sqlite3.connect(str(ADMIN_DB_PATH), timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA busy_timeout=10000")
    return connection


def init_admin_db() -> None:
    ADMIN_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _connect() as connection:
        connection.execute("CREATE TABLE IF NOT EXISTS administrators (username TEXT PRIMARY KEY, password_hash TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, last_login_at TEXT)")
        connection.execute("CREATE TABLE IF NOT EXISTS admin_audit_log (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL, action TEXT NOT NULL, target TEXT NOT NULL DEFAULT '', detail TEXT NOT NULL DEFAULT '', remote_addr TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)")
    try:
        ADMIN_DB_PATH.chmod(0o600)
    except OSError:
        pass


def _valid_username(username: str) -> bool:
    return 3 <= len(username) <= 64 and all(char.isalnum() or char in "._-" for char in username)


def bootstrap_admin_from_env() -> None:
    """Create the initial administrator once, without replacing later password changes."""
    username = os.environ.get("FANTASYCUBE_ADMIN_USERNAME", "").strip()
    password = os.environ.get("FANTASYCUBE_ADMIN_PASSWORD", "")
    if not username and not password:
        return
    if not _valid_username(username) or len(password) < 12:
        raise RuntimeError("administrator bootstrap requires a valid username and a password of at least 12 characters")
    with _connect() as connection:
        if not connection.execute("SELECT 1 FROM administrators LIMIT 1").fetchone():
            connection.execute("INSERT INTO administrators (username, password_hash) VALUES (?, ?)", (username, generate_password_hash(password)))


def set_admin_password(username: str, password: str) -> None:
    """Provision or rotate an account from a trusted server-side command or test."""
    username = str(username or "").strip()
    if not _valid_username(username) or len(password or "") < 12:
        raise ValueError("invalid administrator credentials")
    with _connect() as connection:
        connection.execute("INSERT INTO administrators (username, password_hash) VALUES (?, ?) ON CONFLICT(username) DO UPDATE SET password_hash=excluded.password_hash, updated_at=CURRENT_TIMESTAMP", (username, generate_password_hash(password)))


def audit(username: str, action: str, target: str = "", detail: str = "") -> None:
    with _connect() as connection:
        connection.execute("INSERT INTO admin_audit_log (username, action, target, detail, remote_addr) VALUES (?, ?, ?, ?, ?)", (username[:64], action[:80], target[:128], detail[:240], str(request.remote_addr or "")[:64]))


def list_audit_events(limit: int = 100) -> list[dict]:
    with _connect() as connection:
        rows = connection.execute("SELECT id, username, action, target, detail, remote_addr, created_at FROM admin_audit_log ORDER BY id DESC LIMIT ?", (max(1, min(int(limit), 200)),)).fetchall()
    return [dict(row) for row in rows]


def _too_many_attempts(remote_addr: str) -> bool:
    now = time.monotonic()
    attempts = _login_attempts[remote_addr]
    while attempts and now - attempts[0] > LOGIN_WINDOW_SECONDS:
        attempts.popleft()
    return len(attempts) >= MAX_LOGIN_ATTEMPTS


def authenticate(username: str, password: str) -> bool:
    remote_addr = str(request.remote_addr or "")
    if _too_many_attempts(remote_addr):
        return False
    with _connect() as connection:
        row = connection.execute("SELECT username, password_hash FROM administrators WHERE username=?", (username,)).fetchone()
        valid = bool(row and check_password_hash(row["password_hash"], password))
        if valid:
            connection.execute("UPDATE administrators SET last_login_at=CURRENT_TIMESTAMP WHERE username=?", (username,))
    if not valid:
        _login_attempts[remote_addr].append(time.monotonic())
    return valid


def current_admin() -> str:
    return str(session.get("admin_username") or "")


def require_admin(*, csrf: bool = False):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            username = current_admin()
            if not username:
                return jsonify({"error": "administrator authentication required"}), 401
            if csrf and not secrets.compare_digest(str(session.get("admin_csrf") or ""), str(request.headers.get("X-FantasyCube-Admin-CSRF") or "")):
                return jsonify({"error": "invalid administrator request token"}), 403
            g.admin_username = username
            return view(*args, **kwargs)
        return wrapped
    return decorator


def establish_admin_session(username: str) -> str:
    session["admin_username"] = username
    session["admin_csrf"] = secrets.token_urlsafe(32)
    session.permanent = True
    return session["admin_csrf"]


init_admin_db()
bootstrap_admin_from_env()
