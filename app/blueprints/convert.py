# -*- coding: utf-8 -*-
from flask import Blueprint, request, send_file, jsonify
from utils import cleanup, make_tmp, send_pdf, send_zip, get_files, page_range_spec, hex_to_rgb, pdf_pages_to_images
import io, os, re, zipfile, tempfile, json, base64
from pypdf import PdfReader, PdfWriter
from PIL import Image, ImageFilter, ImageEnhance, ImageDraw, ImageFont
import pypdfium2 as pdfium
import pdfplumber

from reportlab.pdfgen import canvas as rl_canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
import reportlab

convert_bp = Blueprint('convert', __name__)

# ================================================================

@convert_bp.route("/api/v1/convert/pdf/img", methods=["POST"])
def pdf_to_img():
    files, err, code = get_files()
    if err: return jsonify({"error": err}), code
    fmt = request.form.get("imageFormat", "png").lower()
    if fmt not in {"png", "jpg", "webp", "tiff"}:
        return jsonify({"error": "unsupported image format"}), 400
    color_type = request.form.get("colorType", "color")
    dpi = max(50, min(int(request.form.get("dpi", 200)), 300))
    try:
        pdf_bytes = files[0].stream.read()
        images = pdf_pages_to_images(pdf_bytes, dpi=dpi)
        if not images:
            return jsonify({"error": "no pages"}), 500
        if len(images) == 1:
            buf = io.BytesIO()
            img = images[0]
            if color_type == "grayscale": img = img.convert("L")
            elif color_type == "blackwhite": img = img.convert("1")
            fmt_save = "JPEG" if fmt == "jpg" else fmt.upper()
            img.save(buf, format=fmt_save)
            buf.seek(0)
            return send_file(buf, mimetype=f"image/{fmt}",
                             as_attachment=True, download_name=f"page1.{fmt}")
        else:
            files_dict = {}
            for i, img in enumerate(images):
                if color_type == "grayscale": img = img.convert("L")
                elif color_type == "blackwhite": img = img.convert("1")
                buf2 = io.BytesIO()
                fmt_save = "JPEG" if fmt == "jpg" else fmt.upper()
                img.save(buf2, format=fmt_save)
                files_dict[f"page_{i+1}.{fmt}"] = buf2.getvalue()
            return send_zip(files_dict, "images.zip")
    except Exception as e:
        return jsonify({"error": str(e)}), 500



@convert_bp.route("/api/v1/convert/img/pdf", methods=["POST"])
def img_to_pdf():
    files, err, code = get_files()
    if err: return jsonify({"error": err}), code
    color_type = request.form.get("colorType", "color")
    writer = PdfWriter()
    for f in files:
        img = Image.open(f.stream).convert("RGB")
        if color_type == "grayscale": img = img.convert("L").convert("RGB")
        elif color_type == "blackwhite": img = img.convert("1").convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="PDF")
        buf.seek(0)
        img_reader = PdfReader(buf)
        writer.add_page(img_reader.pages[0])
    return send_pdf(writer, "converted.pdf")



@convert_bp.route("/api/v1/convert/file/pdf", methods=["POST"])
def office_to_pdf():
    files, err, code = get_files()
    if err: return jsonify({"error": err}), code
    f = files[0]
    fname = (f.filename or "").lower()
    tmp_src = make_tmp(os.path.splitext(f.filename or "input.docx")[1])
    with open(tmp_src, "wb") as wf:
        wf.write(f.stream.read())
    try:
        if fname.endswith((".docx", ".doc")):
            from docx import Document
            doc = Document(tmp_src)
            buf = io.BytesIO()
            c = rl_canvas.Canvas(buf, pagesize=A4)
            c.setFont("Helvetica", 11)
            y = A4[1] - 50
            for para in doc.paragraphs:
                if para.text.strip():
                    for line in para.text.split("\n"):
                        if y < 50:
                            c.showPage()
                            c.setFont("Helvetica", 11)
                            y = A4[1] - 50
                        c.drawString(50, y, line[:120])
                        y -= 15
            c.save()
            buf.seek(0)
            cleanup(tmp_src)
            return send_file(buf, mimetype="application/pdf",
                             as_attachment=True, download_name="converted.pdf")
        elif fname.endswith(".xlsx"):
            import openpyxl
            wb = openpyxl.load_workbook(tmp_src)
            ws = wb.active
            buf = io.BytesIO()
            c = rl_canvas.Canvas(buf, pagesize=A4)
            c.setFont("Helvetica", 8)
            y = A4[1] - 30
            for row in ws.iter_rows(values_only=True):
                text = " | ".join([str(cell) if cell is not None else "" for cell in row])
                if y < 30:
                    c.showPage(); c.setFont("Helvetica", 8); y = A4[1] - 30
                c.drawString(30, y, text[:150])
                y -= 12
            c.save()
            buf.seek(0)
            cleanup(tmp_src)
            return send_file(buf, mimetype="application/pdf",
                             as_attachment=True, download_name="converted.pdf")
        elif fname.endswith(".pptx"):
            from pptx import Presentation
            prs = Presentation(tmp_src)
            buf = io.BytesIO()
            c = rl_canvas.Canvas(buf, pagesize=A4)
            for slide in prs.slides:
                c.setFont("Helvetica-Bold", 14)
                y = A4[1] - 50
                for shape in slide.shapes:
                    if shape.has_text_frame:
                        for para in shape.text_frame.paragraphs:
                            if para.text.strip():
                                c.drawString(50, y, para.text[:120])
                                y -= 16
                c.showPage()
            c.save()
            buf.seek(0)
            cleanup(tmp_src)
            return send_file(buf, mimetype="application/pdf",
                             as_attachment=True, download_name="converted.pdf")
        else:
            cleanup(tmp_src)
            return jsonify({"error": "unsupported file type"}), 400
    except Exception as e:
        cleanup(tmp_src)
        return jsonify({"error": str(e)}), 500



@convert_bp.route("/api/v1/convert/pdf/word", methods=["POST"])
def pdf_to_word():
    files, err, code = get_files()
    if err: return jsonify({"error": err}), code
    tmp_src = make_tmp(".pdf")
    with open(tmp_src, "wb") as wf:
        wf.write(files[0].stream.read())
    try:
        from docx import Document
        doc = Document()
        with pdfplumber.open(tmp_src) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    for line in text.split("\n"):
                        doc.add_paragraph(line)
                doc.add_paragraph("--- Page Break ---")
        buf = io.BytesIO()
        doc.save(buf)
        buf.seek(0)
        cleanup(tmp_src)
        return send_file(buf,
            mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            as_attachment=True, download_name="converted.docx")
    except Exception as e:
        cleanup(tmp_src)
        return jsonify({"error": str(e)}), 500



@convert_bp.route("/api/v1/convert/pdf/xlsx", methods=["POST"])
def pdf_to_excel():
    files, err, code = get_files()
    if err: return jsonify({"error": err}), code
    tmp_src = make_tmp(".pdf")
    with open(tmp_src, "wb") as wf:
        wf.write(files[0].stream.read())
    try:
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        with pdfplumber.open(tmp_src) as pdf:
            row_idx = 1
            for page in pdf.pages:
                tables = page.extract_tables()
                for table in tables:
                    for row in table:
                        for col_idx, cell in enumerate(row, 1):
                            ws.cell(row=row_idx, column=col_idx,
                                    value=str(cell) if cell else "")
                        row_idx += 1
                    row_idx += 1
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        cleanup(tmp_src)
        return send_file(buf,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True, download_name="converted.xlsx")
    except Exception as e:
        cleanup(tmp_src)
        return jsonify({"error": str(e)}), 500



@convert_bp.route("/api/v1/convert/pdf/text", methods=["POST"])
def pdf_to_text():
    files, err, code = get_files()
    if err: return jsonify({"error": err}), code
    tmp_src = make_tmp(".pdf")
    with open(tmp_src, "wb") as wf:
        wf.write(files[0].stream.read())
    try:
        parts = []
        with pdfplumber.open(tmp_src) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text: parts.append(text)
        cleanup(tmp_src)
        buf = io.BytesIO("\n\n".join(parts).encode("utf-8"))
        return send_file(buf, mimetype="text/plain",
                         as_attachment=True, download_name="extracted.txt")
    except Exception as e:
        cleanup(tmp_src)
        return jsonify({"error": str(e)}), 500


