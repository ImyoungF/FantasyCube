# -*- coding: utf-8 -*-
from flask import Blueprint, request, send_file, jsonify
from utils import cleanup, make_tmp, send_pdf, send_zip, get_files, page_range_spec, hex_to_rgb, pdf_pages_to_images
import io, os, re, zipfile, tempfile, json, base64
from pathlib import Path
from pypdf import PdfReader, PdfWriter
from PIL import Image, ImageFilter, ImageEnhance, ImageDraw, ImageFont
import pypdfium2 as pdfium
import pdfplumber
import fitz

from compression_engine import compress_pdf_quality_aware

from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.units import mm

misc_bp = Blueprint('misc', __name__)

@misc_bp.route("/api/v1/misc/add-page-numbers", methods=["POST"])
def add_page_numbers():
    files, err, code = get_files()
    if err:
        return jsonify({"error": err}), code
    position = request.form.get("position", "bottom")
    if position not in {"bottom", "top"}:
        return jsonify({"error": "invalid position"}), 400
    try:
        font_size = max(6, min(int(request.form.get("fontSize", 12)), 72))
        first_page = int(request.form.get("firstPage", 1))
    except (TypeError, ValueError):
        return jsonify({"error": "invalid page-number options"}), 400

    reader = PdfReader(files[0].stream)
    writer = PdfWriter()
    for i, page in enumerate(reader.pages):
        width = float(page.mediabox.width)
        height = float(page.mediabox.height)
        overlay = io.BytesIO()
        c = rl_canvas.Canvas(overlay, pagesize=(width, height))
        c.setFont("Helvetica", font_size)
        c.setFillColorRGB(0.4, 0.4, 0.4)
        margin = max(18, font_size * 1.5)
        y_pos = margin if position == "bottom" else height - margin
        c.drawCentredString(width / 2, y_pos, str(first_page + i))
        c.save()
        overlay.seek(0)
        writer.add_page(page)
        writer.pages[-1].merge_page(PdfReader(overlay).pages[0])
    return send_pdf(writer, "numbered.pdf")

# ================================================================
#  Security
# ================================================================


# ================================================================


@misc_bp.route("/api/v1/misc/compress-pdf", methods=["POST"])
def compress_pdf():
    """Compatibility endpoint for quality-aware compression.

    New UI clients use the background job endpoint, while this synchronous
    route remains available for API users.
    """
    files, err, code = get_files()
    if err:
        return jsonify({"error": err}), code
    profile = request.form.get("profile", "smart").strip().lower()
    if profile not in {"lossless", "smart", "balanced", "strong"}:
        profile = "smart"
    try:
        quality_floor = max(90.0, min(float(request.form.get("qualityFloor", 99.0)), 100.0))
    except (TypeError, ValueError):
        quality_floor = 99.0
    try:
        with tempfile.TemporaryDirectory(prefix="fantasycube-compress-") as folder:
            source = Path(folder) / "input.pdf"
            target = Path(folder) / "compressed.pdf"
            files[0].save(source)
            report = compress_pdf_quality_aware(
                source, target, profile=profile, quality_floor=quality_floor, timeout=900
            )
            # The compatibility route uses a TemporaryDirectory.  Buffer the
            # selected result before leaving the context so Flask never tries
            # to stream a file that has already been removed.
            response = send_file(
                io.BytesIO(target.read_bytes()),
                mimetype="application/pdf",
                as_attachment=True,
                download_name="compressed.pdf",
            )
            response.headers["X-Compression-Savings"] = str(report["savings_percent"])
            response.headers["X-Visual-Quality"] = str(report["visual_score"])
            response.headers["X-Compression-Engine"] = report["engine"]
            return response
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify({"error": "unable to compress PDF"}), 500



@misc_bp.route("/api/v1/misc/extract-images", methods=["POST"])
def extract_images():
    files, err, code = get_files()
    if err: return jsonify({"error": err}), code
    reader = PdfReader(files[0].stream)
    files_dict = {}
    for page_num, page in enumerate(reader.pages):
        for img_key in page.images:
            try:
                img_data = page.images[img_key]
                ext = img_data.name.split(".")[-1] if "." in img_data.name else "png"
                files_dict[f"page{page_num+1}_{img_key}.{ext}"] = img_data.data
            except Exception:
                pass
    if not files_dict:
        return jsonify({"error": "no images found"}), 200
    return send_zip(files_dict, "extracted_images.zip")



@misc_bp.route("/api/v1/misc/remove-blanks", methods=["POST"])
def remove_blanks():
    """Remove only pages with no text, images, or vector drawings."""
    files, err, code = get_files()
    if err:
        return jsonify({"error": err}), code
    try:
        pdf_bytes = files[0].stream.read()
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        reader = PdfReader(io.BytesIO(pdf_bytes))
        writer = PdfWriter()
        removed = 0
        try:
            for i, page in enumerate(doc):
                has_text = bool(page.get_text("text").strip())
                has_images = bool(page.get_images(full=True))
                has_drawings = bool(page.get_drawings())
                if has_text or has_images or has_drawings:
                    writer.add_page(reader.pages[i])
                else:
                    removed += 1
        finally:
            doc.close()
        if len(writer.pages) == 0:
            return jsonify({"error": "all pages were blank"}), 400
        response = send_pdf(writer, "no_blanks.pdf")
        response.headers["X-Removed-Blank-Pages"] = str(removed)
        return response
    except Exception:
        return jsonify({"error": "unable to remove blank pages"}), 500


# ================================================================
#  NEW: OCR
# ================================================================


# ================================================================

