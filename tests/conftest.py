from __future__ import annotations

import atexit
import io
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "app"
TEST_STATE = Path(tempfile.mkdtemp(prefix="fantasycube-tests-"))
os.environ["FANTASYCUBE_DATA_DIR"] = str(TEST_STATE / "data")
os.environ["FANTASYCUBE_JOB_DB"] = str(TEST_STATE / "data" / "jobs.sqlite3")
os.environ["FANTASYCUBE_MESSAGE_DB"] = str(TEST_STATE / "data" / "messages.sqlite3")
os.environ["FANTASYCUBE_JOB_ROOT"] = str(TEST_STATE / "jobs")
os.environ.setdefault("FANTASYCUBE_MAX_CONCURRENT_JOBS", "2")
os.environ["FANTASYCUBE_HOST"] = "127.0.0.1"
os.environ.pop("FANTASYCUBE_API_TOKEN", None)
os.environ.pop("FANTASYCUBE_REQUIRE_AUTH", None)
os.environ.pop("FANTASYCUBE_TRUST_PROXY", None)
atexit.register(lambda: shutil.rmtree(TEST_STATE, ignore_errors=True))

if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from server import app as flask_app  # noqa: E402


@pytest.fixture()
def client():
    flask_app.config.update(TESTING=True)
    return flask_app.test_client()


@pytest.fixture()
def text_pdf_bytes():
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.drawString(72, 720, "FantasyCube repair fixture")
    c.showPage()
    c.drawString(72, 720, "Second page")
    c.save()
    return buf.getvalue()


@pytest.fixture()
def scanned_pdf_bytes():
    image = Image.new("RGB", (1200, 700), "white")
    draw = ImageDraw.Draw(image)
    draw.text((100, 250), "INVOICE 12345", fill="black")
    buf = io.BytesIO()
    image.save(buf, format="PDF", resolution=200)
    return buf.getvalue()
