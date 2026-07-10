# -*- coding: utf-8 -*-
"""PDF watermark, encryption, redaction, and metadata routes."""
from __future__ import annotations

import io
import json
import math
from collections import defaultdict

import fitz
from flask import Blueprint, jsonify, request, send_file
from pypdf import PdfReader, PdfWriter
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas as rl_canvas

from utils import get_files, hex_to_rgb, internal_error, send_pdf

security_bp = Blueprint("security", __name__)


def _error(message: str, status: int = 400):
    return jsonify({"error": message}), status


def _bounded_int(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        value = int(request.form.get(name, default))
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(value, maximum))


def _bounded_float(name: str, default: float, minimum: float, maximum: float) -> float:
    try:
        value = float(request.form.get(name, default))
    except (TypeError, ValueError):
        value = default
    if not math.isfinite(value):
        value = default
    return max(minimum, min(value, maximum))


def _watermark_font(text: str) -> str:
    if text.isascii():
        return "Helvetica"
    try:
        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        return "STSong-Light"
    except Exception:
        return "Helvetica"


def _watermark_overlay(width, height, text, font_name, font_size, opacity, rotation, rgb, width_spacer, height_spacer):
    buffer = io.BytesIO()
    canvas = rl_canvas.Canvas(buffer, pagesize=(width, height))
    canvas.setFillColorRGB(rgb[0] / 255, rgb[1] / 255, rgb[2] / 255)
    canvas.setFont(font_name, font_size)
    if hasattr(canvas, "setFillAlpha"):
        canvas.setFillAlpha(opacity)
    canvas.saveState()
    canvas.translate(width / 2, height / 2)
    canvas.rotate(rotation)
    columns = min(60, int(width / width_spacer) + 4)
    rows = min(60, int(height / height_spacer) + 4)
    for row in range(-rows, rows + 1):
        for column in range(-columns, columns + 1):
            canvas.drawCentredString(column * width_spacer, row * height_spacer, text)
    canvas.restoreState()
    canvas.save()
    buffer.seek(0)
    return buffer


def _copy_metadata(reader: PdfReader, writer: PdfWriter) -> None:
    if not reader.metadata:
        return
    metadata = {
        str(key): str(value)[:4096]
        for key, value in reader.metadata.items()
        if key is not None and value is not None
    }
    if metadata:
        writer.add_metadata(metadata)


@security_bp.route("/api/v1/security/add-watermark", methods=["POST"])
def add_watermark():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    text = request.form.get("watermarkText", "机密").strip()[:100]
    if not text:
        return _error("watermark text is required")
    font_size = _bounded_int("fontSize", 40, 6, 200)
    opacity = _bounded_float("opacity", 0.3, 0.05, 1.0)
    rotation = _bounded_float("rotation", 45, -180, 180)
    width_spacer = _bounded_int("widthSpacer", 120, 40, 2000)
    height_spacer = _bounded_int("heightSpacer", 120, 40, 2000)
    try:
        rgb = hex_to_rgb(request.form.get("customColor", "#ff0000"))
        reader = PdfReader(files[0].stream)
        writer = PdfWriter()
        font_name = _watermark_font(text)
        cache = {}
        buffers = []
        try:
            for page in reader.pages:
                width = float(page.mediabox.width)
                height = float(page.mediabox.height)
                key = (round(width, 3), round(height, 3))
                if key not in cache:
                    overlay_buffer = _watermark_overlay(
                        width, height, text, font_name, font_size, opacity,
                        rotation, rgb, width_spacer, height_spacer,
                    )
                    buffers.append(overlay_buffer)
                    cache[key] = PdfReader(overlay_buffer).pages[0]
                writer.add_page(page)
                writer.pages[-1].merge_page(cache[key])
            return send_pdf(writer, "watermarked.pdf")
        finally:
            for buffer in buffers:
                buffer.close()
    except ValueError as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to add watermark")


@security_bp.route("/api/v1/security/add-password", methods=["POST"])
def add_password():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    password = request.form.get("password", "")
    if not password:
        return _error("password is required")
    if len(password.encode("utf-8")) > 256:
        return _error("password is too long")
    try:
        reader = PdfReader(files[0].stream)
        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        _copy_metadata(reader, writer)
        writer.encrypt(password, algorithm="AES-256")
        return send_pdf(writer, "encrypted.pdf")
    except Exception:
        return internal_error("unable to encrypt PDF")


@security_bp.route("/api/v1/security/remove-password", methods=["POST"])
def remove_password():
    files, error, status = get_files(max_files=1, allow_encrypted=True)
    if error:
        return _error(error, status)
    password = request.form.get("password", "")
    if len(password.encode("utf-8")) > 256:
        return _error("password is too long")
    try:
        reader = PdfReader(files[0].stream)
        if reader.is_encrypted and not reader.decrypt(password):
            return _error("incorrect password")
        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        _copy_metadata(reader, writer)
        return send_pdf(writer, "decrypted.pdf")
    except Exception:
        return internal_error("unable to decrypt PDF")


@security_bp.route("/api/v1/security/redact", methods=["POST"])
def redact():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    terms = [term.strip() for term in request.form.get("redactText", "").split(",") if term.strip()]
    if not terms:
        return _error("no search terms provided")
    if len(terms) > 50 or any(len(term) > 200 for term in terms):
        return _error("too many or overly long search terms")
    try:
        document = fitz.open(stream=files[0].stream.read(), filetype="pdf")
        try:
            for page in document:
                matches = 0
                for term in terms:
                    areas = page.search_for(term)
                    matches += len(areas)
                    if matches > 10_000:
                        raise ValueError("too many redaction matches")
                    for area in areas:
                        page.add_redact_annot(area, fill=(0, 0, 0))
                if matches:
                    page.apply_redactions()
            buffer = io.BytesIO()
            document.save(buffer, garbage=4, deflate=True)
        finally:
            document.close()
        buffer.seek(0)
        return send_file(buffer, mimetype="application/pdf", as_attachment=True, download_name="redacted.pdf")
    except ValueError as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to redact PDF")


def _normalized_rect(item: dict, page) -> fitz.Rect:
    try:
        x, y, width, height = (float(item[key]) for key in ("x", "y", "w", "h"))
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("invalid redaction rectangle") from exc
    if not all(math.isfinite(value) for value in (x, y, width, height)):
        raise ValueError("invalid redaction rectangle")
    if item.get("normalized", False):
        nx, ny, nw, nh = x, y, width, height
    else:
        try:
            canvas_width = float(item["canvasWidth"])
            canvas_height = float(item["canvasHeight"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("redaction coordinates must be normalized") from exc
        if not all(math.isfinite(value) and value > 0 for value in (canvas_width, canvas_height)):
            raise ValueError("invalid canvas size")
        nx, ny, nw, nh = x / canvas_width, y / canvas_height, width / canvas_width, height / canvas_height
    if nw <= 0 or nh <= 0:
        raise ValueError("empty redaction rectangle")
    x0 = max(0.0, min(1.0, nx)) * page.rect.width
    y0 = max(0.0, min(1.0, ny)) * page.rect.height
    x1 = max(0.0, min(1.0, nx + nw)) * page.rect.width
    y1 = max(0.0, min(1.0, ny + nh)) * page.rect.height
    if x1 <= x0 or y1 <= y0:
        raise ValueError("redaction rectangle is outside the page")
    return fitz.Rect(x0, y0, x1, y1)


@security_bp.route("/api/v1/security/redact-area", methods=["POST"])
def redact_area():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    try:
        redactions = json.loads(request.form.get("redactions", "[]"))
    except (TypeError, json.JSONDecodeError):
        return _error("invalid redactions data")
    if not isinstance(redactions, list) or not redactions:
        return _error("no redactions provided")
    if len(redactions) > 1000 or any(not isinstance(item, dict) for item in redactions):
        return _error("invalid or excessive redactions")
    try:
        document = fitz.open(stream=files[0].stream.read(), filetype="pdf")
        try:
            grouped = defaultdict(list)
            for item in redactions:
                page_number = int(item.get("page", -1))
                if not 0 <= page_number < len(document):
                    raise ValueError("invalid page number")
                grouped[page_number].append(item)
            for page_number, items in grouped.items():
                page = document[page_number]
                for item in items:
                    page.add_redact_annot(_normalized_rect(item, page), fill=(0, 0, 0))
                page.apply_redactions()
            buffer = io.BytesIO()
            document.save(buffer, garbage=4, deflate=True)
        finally:
            document.close()
        buffer.seek(0)
        return send_file(buffer, mimetype="application/pdf", as_attachment=True, download_name="redacted.pdf")
    except ValueError as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to redact PDF")


@security_bp.route("/api/v1/security/get-info-on-pdf", methods=["POST"])
def get_info():
    files, error, status = get_files(max_files=1, allow_encrypted=True)
    if error:
        return _error(error, status)
    try:
        reader = PdfReader(files[0].stream)
        payload = {"pages": None, "encrypted": reader.is_encrypted, "metadata": {}}
        if not reader.is_encrypted:
            payload["pages"] = len(reader.pages)
            if reader.metadata:
                for key, value in reader.metadata.items():
                    if value is not None:
                        payload["metadata"][str(key)[:200]] = str(value)[:4096]
        return jsonify(payload)
    except Exception:
        return internal_error("unable to read PDF information")
