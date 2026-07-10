"""Smoke tests for the core FantasyCube fixes.

Run from the project root after installing app/requirements.txt:
    python tests/test_core_fixes.py
"""
import io
import json
import sys
import zipfile
from pathlib import Path

import fitz
from pypdf import PdfReader
from reportlab.lib.pagesizes import landscape, letter
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
from server import app  # noqa: E402


def make_sample_pdf():
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    c.drawString(100, 700, "SECRET public text")
    c.showPage()
    c.setPageSize(landscape(letter))
    c.rect(100, 100, 200, 120, stroke=1, fill=0)
    c.showPage()
    c.setPageSize((400, 500))
    c.showPage()
    c.save()
    return buf.getvalue()


PDF = make_sample_pdf()
CLIENT = app.test_client()


def post(path, fields=None):
    data = {key: str(value) for key, value in (fields or {}).items()}
    data["fileInput"] = (io.BytesIO(PDF), "sample.pdf")
    return CLIENT.post(path, data=data, content_type="multipart/form-data")


def main():
    response = CLIENT.get("/health")
    assert response.status_code == 200 and isinstance(response.json.get("tools"), int) and response.json["tools"] > 0

    response = post("/api/v1/security/add-password", {"password": "s3cret"})
    assert response.status_code == 200
    encrypted = PdfReader(io.BytesIO(response.data))
    assert encrypted.is_encrypted and encrypted.decrypt("s3cret")

    response = post("/api/v1/general/split-pages", {"pageNumbers": "all"})
    assert response.status_code == 200 and response.mimetype == "application/zip"
    with zipfile.ZipFile(io.BytesIO(response.data)) as archive:
        assert archive.namelist() == ["page_1.pdf", "page_2.pdf", "page_3.pdf"]

    response = post("/api/v1/misc/remove-blanks")
    assert response.status_code == 200
    assert response.headers["X-Removed-Blank-Pages"] == "1"
    assert len(PdfReader(io.BytesIO(response.data)).pages) == 2

    source = PdfReader(io.BytesIO(PDF))
    source_sizes = [(float(p.mediabox.width), float(p.mediabox.height)) for p in source.pages]
    for path, fields in [
        ("/api/v1/misc/add-page-numbers", {"firstPage": 5, "position": "top"}),
        ("/api/v1/security/add-watermark", {"watermarkText": "机密"}),
    ]:
        response = post(path, fields)
        assert response.status_code == 200
        output = PdfReader(io.BytesIO(response.data))
        output_sizes = [(float(p.mediabox.width), float(p.mediabox.height)) for p in output.pages]
        assert output_sizes == source_sizes

    redactions = json.dumps([
        {"page": 0, "x": 0.10, "y": 0.05, "w": 0.42, "h": 0.16, "normalized": True}
    ])
    response = post("/api/v1/security/redact-area", {"redactions": redactions})
    assert response.status_code == 200
    doc = fitz.open(stream=response.data, filetype="pdf")
    try:
        assert "SECRET" not in doc[0].get_text()
    finally:
        doc.close()

    response = post("/api/v1/general/preview-all-pages", {"dpi": 100})
    assert response.status_code == 200
    assert response.json["total"] == 3 and len(response.json["pages"]) == 3

    print("All core fix tests passed.")


if __name__ == "__main__":
    main()
