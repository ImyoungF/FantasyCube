"""Start a real local FantasyCube server and verify health plus PDF merge."""
from __future__ import annotations

import io
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid

from pypdf import PdfReader, PdfWriter

ROOT = Path(__file__).resolve().parents[1]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _pdf_bytes(width: float) -> bytes:
    writer = PdfWriter()
    writer.add_blank_page(width=width, height=300)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def _multipart(files: list[tuple[str, bytes]]) -> tuple[bytes, str]:
    boundary = f"fantasycube-{uuid.uuid4().hex}"
    body = io.BytesIO()
    for filename, payload in files:
        body.write(f"--{boundary}\r\n".encode())
        body.write(
            (
                'Content-Disposition: form-data; name="fileInput"; '
                f'filename="{filename}"\r\n'
            ).encode()
        )
        body.write(b"Content-Type: application/pdf\r\n\r\n")
        body.write(payload)
        body.write(b"\r\n")
    body.write(f"--{boundary}--\r\n".encode())
    return body.getvalue(), f"multipart/form-data; boundary={boundary}"


def _terminate(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    try:
        if os.name == "nt":
            process.terminate()
        else:
            os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=8)
    except Exception:
        try:
            process.kill()
        except Exception:
            pass


def main() -> int:
    port = _free_port()
    with tempfile.TemporaryDirectory(prefix="fantasycube-smoke-") as temporary:
        data_dir = Path(temporary) / "data"
        env = os.environ.copy()
        env.update(
            {
                "PORT": str(port),
                "FANTASYCUBE_HOST": "127.0.0.1",
                "FANTASYCUBE_DATA_DIR": str(data_dir),
                "FANTASYCUBE_JOB_ROOT": str(data_dir / "jobs"),
                "FANTASYCUBE_JOB_DB": str(data_dir / "jobs.sqlite3"),
                "FANTASYCUBE_MESSAGE_DB": str(data_dir / "messages.sqlite3"),
                "FANTASYCUBE_DISABLE_RATE_LIMIT": "1",
                "PYTHONUNBUFFERED": "1",
            }
        )
        kwargs: dict[str, object] = {
            "cwd": ROOT,
            "env": env,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
        }
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        else:
            kwargs["start_new_session"] = True
        process = subprocess.Popen([sys.executable, "app/server.py"], **kwargs)  # noqa: S603
        try:
            health_url = f"http://127.0.0.1:{port}/api/v1/health"
            deadline = time.monotonic() + 20
            health = None
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    output = (process.stdout.read() if process.stdout else b"").decode("utf-8", "replace")
                    raise RuntimeError(f"server exited during startup:\n{output}")
                try:
                    with urllib.request.urlopen(health_url, timeout=2) as response:  # noqa: S310
                        health = json.load(response)
                    break
                except (OSError, urllib.error.URLError, json.JSONDecodeError):
                    time.sleep(0.2)
            if health is None:
                raise TimeoutError("server did not become healthy")
            if health.get("status") != "ok" or health.get("version") != "1.0.0":
                raise AssertionError(f"unexpected health response: {health}")

            payload, content_type = _multipart(
                [("first.pdf", _pdf_bytes(200)), ("second.pdf", _pdf_bytes(220))]
            )
            request = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/v1/general/merge-pdfs",
                data=payload,
                method="POST",
                headers={"Content-Type": content_type},
            )
            with urllib.request.urlopen(request, timeout=20) as response:  # noqa: S310
                merged = response.read()
                if response.status != 200 or response.headers.get_content_type() != "application/pdf":
                    raise AssertionError("merge endpoint did not return a PDF")
            reader = PdfReader(io.BytesIO(merged))
            if len(reader.pages) != 2:
                raise AssertionError(f"expected 2 merged pages, got {len(reader.pages)}")
            print(f"Smoke test passed: health 1.0.0, merged {len(reader.pages)} pages")
            return 0
        finally:
            _terminate(process)


if __name__ == "__main__":
    raise SystemExit(main())
