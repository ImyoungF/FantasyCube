# -*- coding: utf-8 -*-
from flask import Blueprint, request, send_file, jsonify
from utils import cleanup, make_tmp, send_pdf, send_zip, get_files, page_range_spec, hex_to_rgb, pdf_pages_to_images, pdf_page_count
import io, os, re, zipfile, tempfile, json, base64
from pypdf import PdfReader, PdfWriter
from PIL import Image, ImageFilter, ImageEnhance, ImageDraw, ImageFont
import pypdfium2 as pdfium
import pdfplumber


general_bp = Blueprint('general', __name__)

# ================================================================

@general_bp.route("/api/v1/general/merge-pdfs", methods=["POST"])
def merge_pdfs():
    files, err, code = get_files()
    if err: return jsonify({"error": err}), code
    writer = PdfWriter()
    for f in files:
        tmp_reader = PdfReader(f.stream)
        for page in tmp_reader.pages:
            writer.add_page(page)
    buf = io.BytesIO()
    writer.write(buf)
    buf.seek(0)
    return send_file(buf, mimetype="application/pdf",
                     as_attachment=True, download_name="merged.pdf")


@general_bp.route("/api/v1/general/split-pages", methods=["POST"])
def split_pages():
    files, err, code = get_files()
    if err:
        return jsonify({"error": err}), code
    reader = PdfReader(files[0].stream)
    total = len(reader.pages)
    pages_val = request.form.get("pageNumbers", "all")
    indices = list(range(total)) if pages_val.strip().lower() == "all" else page_range_spec(pages_val, total)
    if not indices:
        return jsonify({"error": "no valid pages selected"}), 400
    if len(indices) == 1:
        writer = PdfWriter()
        writer.add_page(reader.pages[indices[0]])
        return send_pdf(writer, f"page_{indices[0] + 1}.pdf")

    files_dict = {}
    for idx in indices:
        writer = PdfWriter()
        writer.add_page(reader.pages[idx])
        buf = io.BytesIO()
        writer.write(buf)
        files_dict[f"page_{idx + 1}.pdf"] = buf.getvalue()
    return send_zip(files_dict, "split_pages.zip")


@general_bp.route("/api/v1/general/rotate-multi", methods=["POST"])
def rotate_multi():
    """Rotate individual pages by different angles."""
    files, err, code = get_files()
    if err: return jsonify({"error": err}), code
    try:
        rotations = json.loads(request.form.get("rotations", "{}"))
    except:
        rotations = {}
    reader = PdfReader(files[0].stream)
    writer = PdfWriter()
    for i, page in enumerate(reader.pages):
        angle = int(rotations.get(str(i), 0))
        if angle:
            page.rotate(angle)
        writer.add_page(page)
    return send_pdf(writer, "rotated.pdf")

@general_bp.route("/api/v1/general/rotate-pdf", methods=["POST"])
def rotate_pdf():
    files, err, code = get_files()
    if err: return jsonify({"error": err}), code
    angle = int(request.form.get("angle", 90))
    reader = PdfReader(files[0].stream)
    writer = PdfWriter()
    for page in reader.pages:
        page.rotate(angle)
        writer.add_page(page)
    return send_pdf(writer, "rotated.pdf")


# ---- PDF All Pages Preview (for visual tools) ----

@general_bp.route("/api/v1/general/preview-all-pages", methods=["POST"])
def preview_all_pages():
    files, err, code = get_files()
    if err:
        return jsonify({"error": err}), code
    try:
        dpi = max(50, min(int(request.form.get("dpi", 100)), 120))
        pdf_bytes = files[0].stream.read()
        total = pdf_page_count(pdf_bytes)
        images = pdf_pages_to_images(pdf_bytes, dpi=dpi, max_pages=50)
        import base64 as b64
        result = []
        for i, img in enumerate(images):
            buf = io.BytesIO()
            img.save(buf, format="PNG", optimize=True)
            result.append({
                "page": i + 1,
                "width": img.width,
                "height": img.height,
                "data": b64.b64encode(buf.getvalue()).decode("utf-8"),
            })
        return jsonify({"pages": result, "total": total, "truncated": total > len(result)})
    except (TypeError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify({"error": "unable to preview PDF"}), 500


# ---- PDF Page Preview (for visual crop) ----

@general_bp.route("/api/v1/general/preview-page", methods=["POST"])
def preview_page():
    files, err, code = get_files()
    if err:
        return jsonify({"error": err}), code
    try:
        page_number = max(1, int(request.form.get("page", 1)))
        dpi = max(50, min(int(request.form.get("dpi", 120)), 160))
        pdf_bytes = files[0].stream.read()
        total = pdf_page_count(pdf_bytes)
        if page_number > total:
            return jsonify({"error": "page out of range"}), 400
        images = pdf_pages_to_images(pdf_bytes, dpi=dpi, page_indices=[page_number - 1], max_pages=1)
        if not images:
            return jsonify({"error": "PDF has no pages"}), 400
        buf = io.BytesIO()
        images[0].save(buf, format="PNG", optimize=True)
        buf.seek(0)
        return send_file(buf, mimetype="image/png")
    except (TypeError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception:
        return jsonify({"error": "unable to preview PDF"}), 500


@general_bp.route("/api/v1/general/crop", methods=["POST"])
def crop_pdf():
    files, err, code = get_files()
    if err: return jsonify({"error": err}), code
    x = float(request.form.get("x", 0))
    y = float(request.form.get("y", 0))
    w = float(request.form.get("width", 595))
    h = float(request.form.get("height", 842))
    # Convert from 120 DPI (preview) to 72 DPI (PDF points)
    scale = 72.0 / 120.0
    x *= scale
    y *= scale
    w *= scale
    h *= scale
    reader = PdfReader(files[0].stream)
    writer = PdfWriter()
    for page in reader.pages:
        page.mediabox.lower_left = (x, page.mediabox.height - y - h)
        page.mediabox.upper_right = (x + w, page.mediabox.height - y)
        writer.add_page(page)
    return send_pdf(writer, "cropped.pdf")



@general_bp.route("/api/v1/general/remove-pages", methods=["POST"])
def remove_pages():
    files, err, code = get_files()
    if err: return jsonify({"error": err}), code
    val = request.form.get("pageNumbers", "")
    reader = PdfReader(files[0].stream)
    total = len(reader.pages)
    remove_indices = set(page_range_spec(val, total)) if val else set()
    writer = PdfWriter()
    for i in range(total):
        if i not in remove_indices:
            writer.add_page(reader.pages[i])
    return send_pdf(writer, "pages_removed.pdf")
# ================================================================
#  NEW: Extract Pages (keep only specified pages)
# ================================================================


# ================================================================

@general_bp.route("/api/v1/general/extract-pages", methods=["POST"])
def extract_pages():
    files, err, code = get_files()
    if err: return jsonify({"error": err}), code
    val = request.form.get("pageNumbers", "")
    reader = PdfReader(files[0].stream)
    total = len(reader.pages)
    keep_indices = set(page_range_spec(val, total)) if val else set(range(total))
    writer = PdfWriter()
    for i in range(total):
        if i in keep_indices:
            writer.add_page(reader.pages[i])
    return send_pdf(writer, "pages_extracted.pdf")

# ================================================================
#  NEW: Auto Redact (redact common patterns)
# ================================================================

