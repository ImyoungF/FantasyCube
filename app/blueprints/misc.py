# -*- coding: utf-8 -*-
"""Miscellaneous PDF utilities."""
from __future__ import annotations

import io
import tempfile
from pathlib import Path

import fitz
from flask import Blueprint, jsonify, request, send_file
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas as rl_canvas

from compression_engine import compress_pdf_quality_aware
from utils import MAX_ARCHIVE_OUTPUT, get_files, internal_error, safe_archive_name, send_pdf, send_zip

misc_bp = Blueprint("misc", __name__)
MAX_EXTRACTED_IMAGES = 5_000


def _error(message: str, status: int = 400):
    return jsonify({"error": message}), status


@misc_bp.route("/api/v1/misc/add-page-numbers", methods=["POST"])
def add_page_numbers():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    position = request.form.get("position", "bottom")
    if position not in {"bottom", "top"}:
        return _error("invalid position")
    try:
        font_size = max(6, min(int(request.form.get("fontSize", 12)), 72))
        first_page = int(request.form.get("firstPage", request.form.get("startNumber", 1)))
        if not -1_000_000 <= first_page <= 1_000_000:
            raise ValueError("first page number is out of range")
        reader = PdfReader(files[0].stream)
        writer = PdfWriter()
        for index, page in enumerate(reader.pages):
            width = float(page.mediabox.width)
            height = float(page.mediabox.height)
            overlay = io.BytesIO()
            canvas = rl_canvas.Canvas(overlay, pagesize=(width, height))
            canvas.setFont("Helvetica", font_size)
            canvas.setFillColorRGB(0.4, 0.4, 0.4)
            margin = max(18, font_size * 1.5)
            y_position = margin if position == "bottom" else height - margin
            canvas.drawCentredString(width / 2, y_position, str(first_page + index))
            canvas.save()
            overlay.seek(0)
            writer.add_page(page)
            writer.pages[-1].merge_page(PdfReader(overlay).pages[0])
            overlay.close()
        return send_pdf(writer, "numbered.pdf")
    except ValueError as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to add page numbers")


@misc_bp.route("/api/v1/misc/compress-pdf", methods=["POST"])
def compress_pdf():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    profile = request.form.get("profile", "smart").strip().lower()
    if profile not in {"lossless", "smart", "balanced", "strong"}:
        return _error("invalid compression profile")
    try:
        quality_floor = float(request.form.get("qualityFloor", 99.0))
        if not 90 <= quality_floor <= 100:
            raise ValueError("qualityFloor must be between 90 and 100")
        with tempfile.TemporaryDirectory(prefix="fantasycube-compress-") as folder:
            source = Path(folder) / "input.pdf"
            target = Path(folder) / "compressed.pdf"
            files[0].save(source)
            report = compress_pdf_quality_aware(
                source,
                target,
                profile=profile,
                quality_floor=quality_floor,
                timeout=900,
            )
            response = send_file(
                io.BytesIO(target.read_bytes()),
                mimetype="application/pdf",
                as_attachment=True,
                download_name="compressed.pdf",
            )
            response.headers["X-Compression-Savings"] = str(report["savings_percent"])
            response.headers["X-Visual-Quality"] = str(report["visual_score"])
            response.headers["X-Compression-Engine"] = str(report["engine"]).encode("ascii", "ignore").decode().strip() or "compression"
            return response
    except ValueError as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to compress PDF")


@misc_bp.route("/api/v1/misc/extract-images", methods=["POST"])
def extract_images():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    try:
        reader = PdfReader(files[0].stream)

        def extracted_entries():
            total_size = 0
            image_count = 0
            for page_number, page in enumerate(reader.pages, start=1):
                for image_number, image in enumerate(page.images, start=1):
                    image_count += 1
                    if image_count > MAX_EXTRACTED_IMAGES:
                        raise ValueError("PDF contains too many embedded images")
                    data = image.data
                    total_size += len(data)
                    if total_size > MAX_ARCHIVE_OUTPUT:
                        raise ValueError("extracted images exceed the safe output limit")
                    original_name = safe_archive_name(
                        getattr(image, "name", ""),
                        f"image_{image_number}.bin",
                    )
                    suffix = Path(original_name).suffix.lower()
                    if not suffix or len(suffix) > 10:
                        suffix = ".bin"
                    yield f"page{page_number}_image{image_number}{suffix}", data

        return send_zip(
            extracted_entries(),
            "extracted_images.zip",
            empty_error="no images found",
        )
    except ValueError as exc:
        message = str(exc)
        if message == "no images found":
            return _error(message, 404)
        return _error(message, 413 if "limit" in message or "too many" in message else 400)
    except Exception:
        return internal_error("unable to extract images")


@misc_bp.route("/api/v1/misc/remove-blanks", methods=["POST"])
def remove_blanks():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    try:
        pdf_bytes = files[0].stream.read()
        document = fitz.open(stream=pdf_bytes, filetype="pdf")
        reader = PdfReader(io.BytesIO(pdf_bytes))
        writer = PdfWriter()
        removed = 0
        try:
            for index, page in enumerate(document):
                has_content = bool(
                    page.get_text("text").strip()
                    or page.get_images(full=True)
                    or page.get_drawings()
                    or list(page.annots() or [])
                    or list(page.widgets() or [])
                )
                if has_content:
                    writer.add_page(reader.pages[index])
                else:
                    removed += 1
        finally:
            document.close()
        if not writer.pages:
            return _error("all pages were blank")
        response = send_pdf(writer, "no_blanks.pdf")
        response.headers["X-Removed-Blank-Pages"] = str(removed)
        return response
    except Exception:
        return internal_error("unable to remove blank pages")
