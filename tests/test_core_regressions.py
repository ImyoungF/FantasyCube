from __future__ import annotations

import io
import json
import zipfile

import fitz
import pytest
from pypdf import PdfReader
from reportlab.lib.pagesizes import landscape, letter
from reportlab.pdfgen import canvas


@pytest.fixture()
def mixed_pdf_bytes():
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


def post_pdf(client, path, pdf_bytes, fields=None):
    data = {key: str(value) for key, value in (fields or {}).items()}
    data["fileInput"] = (io.BytesIO(pdf_bytes), "sample.pdf")
    return client.post(path, data=data, content_type="multipart/form-data")


def test_core_fixed_operations(client, mixed_pdf_bytes):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["tools"] == 31

    response = post_pdf(
        client,
        "/api/v1/security/add-password",
        mixed_pdf_bytes,
        {"password": "s3cret"},
    )
    assert response.status_code == 200
    encrypted = PdfReader(io.BytesIO(response.data))
    assert encrypted.is_encrypted
    assert encrypted.decrypt("s3cret")

    response = post_pdf(
        client,
        "/api/v1/general/split-pages",
        mixed_pdf_bytes,
        {"pageNumbers": "all"},
    )
    assert response.status_code == 200
    assert response.mimetype == "application/zip"
    with zipfile.ZipFile(io.BytesIO(response.data)) as archive:
        assert archive.namelist() == ["page_1.pdf", "page_2.pdf", "page_3.pdf"]

    response = post_pdf(client, "/api/v1/misc/remove-blanks", mixed_pdf_bytes)
    assert response.status_code == 200
    assert response.headers["X-Removed-Blank-Pages"] == "1"
    assert len(PdfReader(io.BytesIO(response.data)).pages) == 2


def test_page_size_is_preserved_for_overlays(client, mixed_pdf_bytes):
    source = PdfReader(io.BytesIO(mixed_pdf_bytes))
    source_sizes = [
        (float(page.mediabox.width), float(page.mediabox.height))
        for page in source.pages
    ]

    cases = [
        ("/api/v1/misc/add-page-numbers", {"firstPage": 5, "position": "top"}),
        ("/api/v1/security/add-watermark", {"watermarkText": "机密"}),
    ]
    for path, fields in cases:
        response = post_pdf(client, path, mixed_pdf_bytes, fields)
        assert response.status_code == 200
        output = PdfReader(io.BytesIO(response.data))
        output_sizes = [
            (float(page.mediabox.width), float(page.mediabox.height))
            for page in output.pages
        ]
        assert output_sizes == source_sizes


def test_normalized_redaction_removes_source_text(client, mixed_pdf_bytes):
    redactions = json.dumps([
        {
            "page": 0,
            "x": 0.10,
            "y": 0.05,
            "w": 0.42,
            "h": 0.16,
            "normalized": True,
        }
    ])
    response = post_pdf(
        client,
        "/api/v1/security/redact-area",
        mixed_pdf_bytes,
        {"redactions": redactions},
    )
    assert response.status_code == 200
    doc = fitz.open(stream=response.data, filetype="pdf")
    try:
        assert "SECRET" not in doc[0].get_text()
    finally:
        doc.close()


def test_preview_all_pages_obeys_page_count(client, mixed_pdf_bytes):
    response = post_pdf(
        client,
        "/api/v1/general/preview-all-pages",
        mixed_pdf_bytes,
        {"dpi": 100},
    )
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["total"] == 3
    assert len(payload["pages"]) == 3


def test_production_react_assets_are_served(client):
    import re

    index = client.get("/")
    assert index.status_code == 200
    script_match = re.search(rb'src="(\.?/assets/[^"]+\.js)"', index.data)
    style_match = re.search(rb'href="(\.?/assets/[^"]+\.css)"', index.data)
    assert script_match and style_match
    script = client.get(script_match.group(1).decode().removeprefix("."))
    style = client.get(style_match.group(1).decode().removeprefix("."))
    assert script.status_code == 200
    assert style.status_code == 200
    assert b"/api/v1/jobs" in script.data
