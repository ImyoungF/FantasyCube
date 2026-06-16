# -*- coding: utf-8 -*-
from collections import defaultdict
import io
import json
import math

from flask import Blueprint, request, send_file, jsonify
from pypdf import PdfReader, PdfWriter
import fitz

from reportlab.pdfgen import canvas as rl_canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont

from utils import get_files, send_pdf, hex_to_rgb

security_bp = Blueprint("security", __name__)


def _bounded_int(name, default, minimum, maximum):
    try:
        value = int(request.form.get(name, default))
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(value, maximum))


def _bounded_float(name, default, minimum, maximum):
    try:
        value = float(request.form.get(name, default))
    except (TypeError, ValueError):
        value = default
    if not math.isfinite(value):
        value = default
    return max(minimum, min(value, maximum))


def _watermark_font(text):
    if text.isascii():
        return "Helvetica"
    try:
        pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
        return "STSong-Light"
    except Exception:
        return "Helvetica"


def _watermark_overlay(width, height, text, font_name, font_size, opacity,
                       rotation, rgb, width_spacer, height_spacer):
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf, pagesize=(width, height))
    c.setFillColorRGB(rgb[0] / 255, rgb[1] / 255, rgb[2] / 255)
    c.setFont(font_name, font_size)
    if hasattr(c, "setFillAlpha"):
        c.setFillAlpha(opacity)
    c.saveState()
    c.translate(width / 2, height / 2)
    c.rotate(rotation)

    cols = min(60, int(width / width_spacer) + 4)
    rows = min(60, int(height / height_spacer) + 4)
    for row in range(-rows, rows + 1):
        for col in range(-cols, cols + 1):
            c.drawCentredString(col * width_spacer, row * height_spacer, text)
    c.restoreState()
    c.save()
    buf.seek(0)
    return buf


@security_bp.route("/api/v1/security/add-watermark", methods=["POST"])
def add_watermark():
    files, err, code = get_files()
    if err:
        return jsonify({"error": err}), code

    wm_text = request.form.get("watermarkText", "机密").strip()[:100]
    if not wm_text:
        return jsonify({"error": "watermark text is required"}), 400
    font_size = _bounded_int("fontSize", 40, 6, 200)
    opacity = _bounded_float("opacity", 0.3, 0.05, 1.0)
    rotation = _bounded_float("rotation", 45, -180, 180)
    width_spacer = _bounded_int("widthSpacer", 120, 40, 2000)
    height_spacer = _bounded_int("heightSpacer", 120, 40, 2000)
    try:
        rgb = hex_to_rgb(request.form.get("customColor", "#ff0000"))
    except Exception:
        return jsonify({"error": "invalid color"}), 400

    reader = PdfReader(files[0].stream)
    writer = PdfWriter()
    font_name = _watermark_font(wm_text)
    overlay_cache = {}

    for page in reader.pages:
        width = float(page.mediabox.width)
        height = float(page.mediabox.height)
        key = (round(width, 3), round(height, 3))
        if key not in overlay_cache:
            overlay_buf = _watermark_overlay(
                width, height, wm_text, font_name, font_size, opacity,
                rotation, rgb, width_spacer, height_spacer,
            )
            overlay_cache[key] = PdfReader(overlay_buf).pages[0]
        writer.add_page(page)
        writer.pages[-1].merge_page(overlay_cache[key])
    return send_pdf(writer, "watermarked.pdf")


@security_bp.route("/api/v1/security/add-password", methods=["POST"])
def add_password():
    files, err, code = get_files()
    if err:
        return jsonify({"error": err}), code
    pw = request.form.get("password", "")
    if not pw:
        return jsonify({"error": "password is required"}), 400
    if len(pw) > 256:
        return jsonify({"error": "password is too long"}), 400

    reader = PdfReader(files[0].stream)
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    if reader.metadata:
        writer.add_metadata(reader.metadata)
    writer.encrypt(pw, algorithm="AES-256")
    return send_pdf(writer, "encrypted.pdf")


@security_bp.route("/api/v1/security/remove-password", methods=["POST"])
def remove_password():
    files, err, code = get_files()
    if err:
        return jsonify({"error": err}), code
    pw = request.form.get("password", "")
    try:
        reader = PdfReader(files[0].stream)
        if reader.is_encrypted and not reader.decrypt(pw):
            return jsonify({"error": "incorrect password"}), 400
        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        if reader.metadata:
            writer.add_metadata(reader.metadata)
        return send_pdf(writer, "decrypted.pdf")
    except Exception:
        return jsonify({"error": "unable to decrypt PDF"}), 400


@security_bp.route("/api/v1/security/redact", methods=["POST"])
def redact():
    """Permanently remove text matching comma-separated search terms."""
    files, err, code = get_files()
    if err:
        return jsonify({"error": err}), code
    terms = [t.strip() for t in request.form.get("redactText", "").split(",") if t.strip()]
    if not terms:
        return jsonify({"error": "no search terms provided"}), 400
    if len(terms) > 100 or any(len(t) > 200 for t in terms):
        return jsonify({"error": "too many or overly long search terms"}), 400

    try:
        doc = fitz.open(stream=files[0].stream.read(), filetype="pdf")
        try:
            for page in doc:
                for term in terms:
                    for area in page.search_for(term):
                        page.add_redact_annot(area, fill=(0, 0, 0))
                page.apply_redactions()
            buf = io.BytesIO()
            doc.save(buf, garbage=4, deflate=True)
        finally:
            doc.close()
        buf.seek(0)
        return send_file(buf, mimetype="application/pdf", as_attachment=True,
                         download_name="redacted.pdf")
    except Exception:
        return jsonify({"error": "unable to redact PDF"}), 500


def _normalized_rect(item, page):
    try:
        x = float(item["x"])
        y = float(item["y"])
        w = float(item["w"])
        h = float(item["h"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("invalid redaction rectangle")
    if not all(math.isfinite(v) for v in (x, y, w, h)):
        raise ValueError("invalid redaction rectangle")

    # New clients send normalized 0..1 coordinates. Legacy clients may send
    # pixel coordinates together with canvasWidth/canvasHeight.
    if item.get("normalized", False):
        nx, ny, nw, nh = x, y, w, h
    else:
        try:
            canvas_w = float(item["canvasWidth"])
            canvas_h = float(item["canvasHeight"])
        except (KeyError, TypeError, ValueError):
            raise ValueError("redaction coordinates must be normalized")
        if canvas_w <= 0 or canvas_h <= 0:
            raise ValueError("invalid canvas size")
        nx, ny, nw, nh = x / canvas_w, y / canvas_h, w / canvas_w, h / canvas_h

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
    """Permanently remove normalized rectangular regions from PDF pages."""
    files, err, code = get_files()
    if err:
        return jsonify({"error": err}), code
    try:
        redactions_data = json.loads(request.form.get("redactions", "[]"))
    except (TypeError, json.JSONDecodeError):
        return jsonify({"error": "invalid redactions data"}), 400
    if not isinstance(redactions_data, list) or not redactions_data:
        return jsonify({"error": "no redactions provided"}), 400
    if len(redactions_data) > 1000:
        return jsonify({"error": "too many redactions"}), 400

    try:
        doc = fitz.open(stream=files[0].stream.read(), filetype="pdf")
        try:
            page_redactions = defaultdict(list)
            for item in redactions_data:
                page_num = int(item.get("page", -1))
                if not 0 <= page_num < len(doc):
                    raise ValueError("invalid page number")
                page_redactions[page_num].append(item)

            for page_num, items in page_redactions.items():
                page = doc[page_num]
                for item in items:
                    page.add_redact_annot(_normalized_rect(item, page), fill=(0, 0, 0))
                page.apply_redactions()

            buf = io.BytesIO()
            doc.save(buf, garbage=4, deflate=True)
        finally:
            doc.close()
        buf.seek(0)
        return send_file(buf, mimetype="application/pdf", as_attachment=True,
                         download_name="redacted.pdf")
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify({"error": "unable to redact PDF"}), 500


@security_bp.route("/api/v1/security/get-info-on-pdf", methods=["POST"])
def get_info():
    files, err, code = get_files()
    if err:
        return jsonify({"error": err}), code
    try:
        reader = PdfReader(files[0].stream)
        info = {"pages": len(reader.pages), "encrypted": reader.is_encrypted, "metadata": {}}
        if reader.metadata:
            for key, value in reader.metadata.items():
                if value is not None:
                    info["metadata"][str(key)] = str(value)
        return jsonify(info)
    except Exception:
        return jsonify({"error": "unable to read PDF information"}), 400
