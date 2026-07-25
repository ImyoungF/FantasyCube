# -*- coding: utf-8 -*-
"""Core PDF page manipulation routes."""
from __future__ import annotations

import base64
import io
import json
import math
from pathlib import Path

from flask import Blueprint, jsonify, request, send_file
from pypdf import PdfReader, PdfWriter

from utils import (
    MAX_PDF_PAGES,
    MAX_RENDER_PAGES,
    get_files,
    internal_error,
    page_range_spec,
    pdf_page_count,
    pdf_pages_to_images,
    send_pdf,
    send_zip,
)

general_bp = Blueprint("general", __name__)


def _error(message: str, status: int = 400):
    return jsonify({"error": message}), status


def _rotation(value) -> int:
    try:
        angle = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("rotation must be 0, 90, 180, or 270") from exc
    angle %= 360
    if angle not in {0, 90, 180, 270}:
        raise ValueError("rotation must be 0, 90, 180, or 270")
    return angle


@general_bp.route("/api/v1/general/merge-pdfs", methods=["POST"])
def merge_pdfs():
    files, error, status = get_files()
    if error:
        return _error(error, status)
    try:
        writer = PdfWriter()
        page_count = 0
        preserve_bookmarks = request.form.get("preserveBookmarks", "true").strip().lower() not in {"0", "false", "no", "off"}
        for upload in files:
            reader = PdfReader(upload.stream, strict=False)
            page_count += len(reader.pages)
            if page_count > MAX_PDF_PAGES:
                return _error(f"merged PDF would exceed {MAX_PDF_PAGES} pages", 413)
            title = Path(upload.filename or "document.pdf").stem or "document"
            writer.append(reader, outline_item=title, import_outline=preserve_bookmarks)
        return send_pdf(writer, "merged.pdf")
    except Exception:
        return internal_error("unable to merge PDFs")


@general_bp.route("/api/v1/general/split-pages", methods=["POST"])
def split_pages():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    try:
        reader = PdfReader(files[0].stream)
        total = len(reader.pages)
        value = request.form.get("pageNumbers", "all")
        indices = page_range_spec(value, total)
        if not indices:
            return _error("no valid pages selected")
        if len(indices) == 1:
            writer = PdfWriter()
            writer.add_page(reader.pages[indices[0]])
            return send_pdf(writer, f"page_{indices[0] + 1}.pdf")

        output: dict[str, bytes] = {}
        for index in indices:
            writer = PdfWriter()
            writer.add_page(reader.pages[index])
            buffer = io.BytesIO()
            writer.write(buffer)
            output[f"page_{index + 1}.pdf"] = buffer.getvalue()
        return send_zip(output, "split_pages.zip")
    except ValueError as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to split PDF")


@general_bp.route("/api/v1/general/rotate-multi", methods=["POST"])
def rotate_multi():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    try:
        rotations = json.loads(request.form.get("rotations", "{}"))
        if not isinstance(rotations, dict):
            raise ValueError("rotations must be a JSON object")
        if len(rotations) > MAX_PDF_PAGES:
            raise ValueError("too many rotation entries")
        reader = PdfReader(files[0].stream)
        writer = PdfWriter()
        for index, page in enumerate(reader.pages):
            angle = _rotation(rotations.get(str(index), 0))
            if angle:
                page.rotate(angle)
            writer.add_page(page)
        return send_pdf(writer, "rotated.pdf")
    except (json.JSONDecodeError, ValueError, TypeError) as exc:
        return _error(str(exc) or "invalid rotations")
    except Exception:
        return internal_error("unable to rotate PDF")


@general_bp.route("/api/v1/general/rotate-pdf", methods=["POST"])
def rotate_pdf():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    try:
        angle = _rotation(request.form.get("angle", 90))
        reader = PdfReader(files[0].stream)
        writer = PdfWriter()
        for page in reader.pages:
            if angle:
                page.rotate(angle)
            writer.add_page(page)
        return send_pdf(writer, "rotated.pdf")
    except ValueError as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to rotate PDF")


@general_bp.route("/api/v1/general/preview-all-pages", methods=["POST"])
def preview_all_pages():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    images = []
    try:
        dpi = max(50, min(int(request.form.get("dpi", 100)), 120))
        start = max(0, int(request.form.get("start", 0)))
        limit = max(1, min(int(request.form.get("limit", 12)), 20))
        pdf_bytes = files[0].stream.read()
        total = pdf_page_count(pdf_bytes)
        preview_cap = min(total, MAX_RENDER_PAGES, MAX_PDF_PAGES)
        end = min(start + limit, preview_cap)
        indices = list(range(start, end)) if start < preview_cap else []
        images = pdf_pages_to_images(
            pdf_bytes,
            dpi=dpi,
            page_indices=indices,
            max_pages=limit,
        )
        result = []
        for offset, image in enumerate(images):
            buffer = io.BytesIO()
            image.save(buffer, format="PNG", optimize=True)
            result.append(
                {
                    "page": start + offset + 1,
                    "width": image.width,
                    "height": image.height,
                    "data": base64.b64encode(buffer.getvalue()).decode("ascii"),
                }
            )
        next_start = end if end < preview_cap else None
        return jsonify(
            {
                "pages": result,
                "total": total,
                "start": start,
                "next_start": next_start,
                "truncated": preview_cap < total,
            }
        )
    except (TypeError, ValueError) as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to preview PDF")
    finally:
        for image in images:
            image.close()


@general_bp.route("/api/v1/general/preview-page", methods=["POST"])
def preview_page():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    images = []
    try:
        page_number = int(request.form.get("page", 1))
        dpi = max(50, min(int(request.form.get("dpi", 120)), 160))
        if page_number < 1:
            raise ValueError("page must be at least 1")
        pdf_bytes = files[0].stream.read()
        total = pdf_page_count(pdf_bytes)
        if page_number > total:
            raise ValueError("page out of range")
        images = pdf_pages_to_images(pdf_bytes, dpi=dpi, page_indices=[page_number - 1], max_pages=1)
        if not images:
            raise ValueError("PDF has no pages")
        buffer = io.BytesIO()
        images[0].save(buffer, format="PNG", optimize=True)
        buffer.seek(0)
        return send_file(buffer, mimetype="image/png")
    except (TypeError, ValueError) as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to preview PDF")
    finally:
        for image in images:
            image.close()


@general_bp.route("/api/v1/general/crop", methods=["POST"])
def crop_pdf():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    try:
        values = [float(request.form.get(name, default)) for name, default in (
            ("x", 0), ("y", 0), ("width", 595), ("height", 842)
        )]
        if not all(math.isfinite(value) for value in values):
            raise ValueError("crop coordinates must be finite")
        x, y, width, height = values
        if x < 0 or y < 0 or width <= 0 or height <= 0:
            raise ValueError("crop area must be positive")

        scale = 72.0 / 120.0
        x, y, width, height = (value * scale for value in values)
        reader = PdfReader(files[0].stream)
        writer = PdfWriter()
        for page in reader.pages:
            page_width = float(page.mediabox.width)
            page_height = float(page.mediabox.height)
            left = min(max(0.0, x), page_width)
            top = min(max(0.0, y), page_height)
            right = min(page_width, left + width)
            bottom = max(0.0, page_height - top - height)
            upper = min(page_height, page_height - top)
            if right - left < 1 or upper - bottom < 1:
                raise ValueError("crop area is outside one or more pages")
            page.cropbox.lower_left = (left, bottom)
            page.cropbox.upper_right = (right, upper)
            writer.add_page(page)
        return send_pdf(writer, "cropped.pdf")
    except (TypeError, ValueError) as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to crop PDF")


@general_bp.route("/api/v1/general/remove-pages", methods=["POST"])
def remove_pages():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    try:
        reader = PdfReader(files[0].stream)
        total = len(reader.pages)
        value = request.form.get("pageNumbers", "")
        if not value.strip():
            return _error("pageNumbers is required")
        remove_indices = set(page_range_spec(value, total))
        if not remove_indices:
            return _error("no valid pages selected")
        if len(remove_indices) >= total:
            return _error("cannot remove every page")
        writer = PdfWriter()
        for index, page in enumerate(reader.pages):
            if index not in remove_indices:
                writer.add_page(page)
        return send_pdf(writer, "pages_removed.pdf")
    except Exception:
        return internal_error("unable to remove pages")


@general_bp.route("/api/v1/general/extract-pages", methods=["POST"])
def extract_pages():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    try:
        reader = PdfReader(files[0].stream)
        total = len(reader.pages)
        value = request.form.get("pageNumbers", "")
        indices = page_range_spec(value, total) if value.strip() else list(range(total))
        if not indices:
            return _error("no valid pages selected")
        writer = PdfWriter()
        for index in indices:
            writer.add_page(reader.pages[index])
        return send_pdf(writer, "pages_extracted.pdf")
    except Exception:
        return internal_error("unable to extract pages")
