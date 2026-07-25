from __future__ import annotations

import io
import json

from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas


def post_pdf(client, path, pdf_bytes, fields=None):
    data = dict(fields or {})
    data["fileInput"] = (io.BytesIO(pdf_bytes), "handbook.pdf")
    return client.post(path, data=data, content_type="multipart/form-data")


def test_bookmark_inspection_export_and_apply(client, text_pdf_bytes):
    response = post_pdf(client, "/api/v1/bookmarks/inspect", text_pdf_bytes)
    assert response.status_code == 200
    assert response.get_json() == {"pages": 2, "bookmarks": []}

    outline = {
        "version": 1,
        "bookmarks": [
            {"title": "第一章", "page": 1, "children": [{"title": "开始", "page": 2, "children": []}]},
        ],
    }
    response = post_pdf(client, "/api/v1/bookmarks/apply", text_pdf_bytes, {"bookmarks": json.dumps(outline)})
    assert response.status_code == 200
    reader = PdfReader(io.BytesIO(response.data))
    assert reader.outline[0].title == "第一章"
    assert reader.get_destination_page_number(reader.outline[0]) == 0
    assert reader.outline[1][0].title == "开始"
    assert reader.get_destination_page_number(reader.outline[1][0]) == 1

    response = post_pdf(client, "/api/v1/bookmarks/export", response.data)
    assert response.status_code == 200
    exported = json.loads(response.data)
    assert exported["bookmarks"] == outline["bookmarks"]


def test_bookmark_apply_rejects_invalid_page_and_depth(client, text_pdf_bytes):
    invalid = [{"title": "越界", "page": 3, "children": []}]
    response = post_pdf(client, "/api/v1/bookmarks/apply", text_pdf_bytes, {"bookmarks": json.dumps(invalid)})
    assert response.status_code == 400
    assert "between 1 and 2" in response.get_json()["error"]

    tree = {"title": "根", "page": 1, "children": []}
    cursor = tree
    for index in range(16):
        child = {"title": str(index), "page": 1, "children": []}
        cursor["children"] = [child]
        cursor = child
    response = post_pdf(client, "/api/v1/bookmarks/apply", text_pdf_bytes, {"bookmarks": json.dumps([tree])})
    assert response.status_code == 400
    assert "nesting" in response.get_json()["error"]


def test_bookmark_suggestions_use_font_size_hierarchy_and_filters(client):
    buffer = io.BytesIO()
    document = canvas.Canvas(buffer)
    document.setFont("Helvetica-Bold", 24)
    document.drawString(72, 740, "Chapter One")
    document.setFont("Helvetica-Bold", 16)
    document.drawString(72, 700, "Getting Started")
    document.setFont("Helvetica", 10)
    document.drawString(72, 670, "This paragraph supplies ordinary body text for baseline detection.")
    document.showPage()
    document.setFont("Helvetica-Bold", 24)
    document.drawString(72, 740, "Chapter Two")
    document.setFont("Helvetica", 10)
    document.drawString(72, 700, "Another ordinary paragraph supplies body text for baseline detection.")
    document.save()

    response = post_pdf(client, "/api/v1/bookmarks/suggest", buffer.getvalue())
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["analysis"]["baseline_size"] == 10.0
    assert payload["bookmarks"] == [
        {"title": "Chapter One", "page": 1, "children": [{"title": "Getting Started", "page": 1, "children": []}]},
        {"title": "Chapter Two", "page": 2, "children": []},
    ]

    response = post_pdf(client, "/api/v1/bookmarks/suggest", buffer.getvalue(), {"ignorePattern": "Getting"})
    assert response.status_code == 200
    assert [item["title"] for item in response.get_json()["bookmarks"]] == ["Chapter One", "Chapter Two"]


def test_merge_creates_file_navigation_and_retains_source_outline(client, text_pdf_bytes):
    source = PdfReader(io.BytesIO(text_pdf_bytes))
    writer = PdfWriter()
    for page in source.pages:
        writer.add_page(page)
    writer.add_outline_item("Source chapter", 0)
    outlined = io.BytesIO()
    writer.write(outlined)

    response = client.post(
        "/api/v1/general/merge-pdfs",
        data={
            "fileInput": [(io.BytesIO(outlined.getvalue()), "first.pdf"), (io.BytesIO(text_pdf_bytes), "second.pdf")],
            "preserveBookmarks": "true",
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    merged = PdfReader(io.BytesIO(response.data))
    assert merged.outline[0].title == "first"
    assert merged.outline[1][0].title == "Source chapter"
    assert merged.outline[2].title == "second"


def test_daily_scan_reorder_and_long_image_routes(client, text_pdf_bytes):
    response = post_pdf(client, "/api/v1/misc/enhance-scan", text_pdf_bytes, {"mode": "contrast", "dpi": "120"})
    assert response.status_code == 200
    assert len(PdfReader(io.BytesIO(response.data)).pages) == 2

    response = post_pdf(client, "/api/v1/misc/reorder-pages", text_pdf_bytes, {"order": json.dumps([1, "blank", 0])})
    assert response.status_code == 200
    assert len(PdfReader(io.BytesIO(response.data)).pages) == 3

    response = post_pdf(client, "/api/v1/misc/pdf-long-image", text_pdf_bytes, {"pageNumbers": "1-2", "dpi": "72"})
    assert response.status_code == 200
    assert response.mimetype == "image/png"
