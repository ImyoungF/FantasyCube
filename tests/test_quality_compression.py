from __future__ import annotations

import io
import shutil
import time
from pathlib import Path

import fitz
import pytest
from PIL import Image, ImageDraw

from compression_engine import compress_pdf_quality_aware, find_ghostscript


def _make_image_pdf(path: Path) -> bytes:
    width, height = 1800, 2500
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    for y in range(height):
        shade = int(248 - 72 * y / height)
        draw.line((0, y, width, y), fill=(shade, 210, int(155 + 70 * y / height)))
    for index in range(180):
        x = (index * 137) % width
        y = (index * 211) % height
        draw.rectangle(
            (x, y, min(width - 1, x + 120), min(height - 1, y + 42)),
            outline=((index * 3) % 255, 70, 150),
            width=3,
        )
        draw.text((x + 6, y + 7), f"FantasyCube {index:03d}", fill=(15, 28, 52))

    jpeg = path.with_suffix(".jpg")
    image.save(jpeg, "JPEG", quality=97, subsampling=0, optimize=False)
    document = fitz.open()
    page = document.new_page(width=595, height=842)
    page.insert_image(page.rect, filename=str(jpeg))
    document.save(path)
    document.close()
    return path.read_bytes()


def _wait_for_terminal(client, job_id: str, timeout: float = 60):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        response = client.get(f"/api/v1/jobs/{job_id}")
        assert response.status_code == 200
        last = response.get_json()
        if last["status"] in {"completed", "failed", "cancelled", "expired"}:
            return last
        time.sleep(0.2)
    pytest.fail(f"job did not finish: {last}")


def test_lossless_profile_never_returns_a_larger_file(tmp_path, text_pdf_bytes):
    source = tmp_path / "source.pdf"
    target = tmp_path / "compressed.pdf"
    source.write_bytes(text_pdf_bytes)

    report = compress_pdf_quality_aware(source, target, profile="lossless", quality_floor=100)

    assert target.exists()
    assert target.stat().st_size <= source.stat().st_size
    assert report["visual_score"] == 100
    assert report["selected_lossless"] is True
    output = fitz.open(target)
    try:
        assert output.page_count == 2
        assert "FantasyCube repair fixture" in output[0].get_text("text")
    finally:
        output.close()


@pytest.mark.skipif(not find_ghostscript(), reason="Ghostscript is not installed")
def test_smart_compression_reduces_image_pdf_and_passes_quality_gate(tmp_path):
    source = tmp_path / "image-heavy.pdf"
    target = tmp_path / "compressed.pdf"
    _make_image_pdf(source)

    report = compress_pdf_quality_aware(
        source,
        target,
        profile="smart",
        quality_floor=99.0,
        timeout=180,
    )

    assert target.stat().st_size < source.stat().st_size * 0.8
    assert report["savings_percent"] > 20
    assert report["visual_score"] >= 99.0
    assert report["inventory"]["images"] >= 1
    accepted_lossy = [item for item in report["candidates"] if item.get("accepted") and not item.get("lossless")]
    assert accepted_lossy
    details = accepted_lossy[0]["quality_details"]
    assert details["edge_score"] >= 98
    assert details["color_score"] >= 98

    output = fitz.open(target)
    try:
        assert output.page_count == 1
        assert round(output[0].rect.width, 1) == 595.0
        assert round(output[0].rect.height, 1) == 842.0
    finally:
        output.close()


def test_background_compression_job_protocol(client, text_pdf_bytes):
    response = client.post(
        "/api/v1/jobs/compress",
        data={
            "profile": "lossless",
            "qualityFloor": "100",
            "fileInput": (io.BytesIO(text_pdf_bytes), "contract.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 202, response.get_data(as_text=True)
    job = response.get_json()
    try:
        finished = _wait_for_terminal(client, job["id"])
        assert finished["status"] == "completed", finished
        assert finished["result"]["profile"] == "lossless"
        assert finished["result"]["visual_score"] == 100
        download = client.get(f"/api/v1/jobs/{job['id']}/download")
        assert download.status_code == 200
        assert download.mimetype == "application/pdf"
    finally:
        client.delete(f"/api/v1/jobs/{job['id']}")


def test_synchronous_compression_compatibility_route_keeps_output_alive(client, text_pdf_bytes):
    response = client.post(
        "/api/v1/misc/compress-pdf",
        data={
            "profile": "lossless",
            "qualityFloor": "100",
            "fileInput": (io.BytesIO(text_pdf_bytes), "sync.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert response.status_code == 200, response.get_data(as_text=True)
    assert response.mimetype == "application/pdf"
    assert response.headers["X-Visual-Quality"] == "100.0"
    document = fitz.open(stream=response.data, filetype="pdf")
    try:
        assert document.page_count == 2
    finally:
        document.close()


def test_capabilities_expose_quality_guard(client):
    response = client.get("/api/v1/jobs/capabilities")
    assert response.status_code == 200
    payload = response.get_json()
    assert payload["lossless_compression"] is True
    assert payload["quality_guard"] is True
    assert payload["smart_compression"] is bool(shutil.which("gs") or shutil.which("gswin64c") or shutil.which("gswin32c"))
