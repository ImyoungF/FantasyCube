# -*- coding: utf-8 -*-
"""PDF, image, text, and basic Office conversion routes."""
from __future__ import annotations

import io
from pathlib import Path

import pdfplumber
from flask import Blueprint, jsonify, request, send_file
from PIL import Image
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas as rl_canvas

from utils import (
    get_files,
    internal_error,
    iter_pdf_page_images,
    pdf_page_count,
    send_pdf,
    send_zip,
)

convert_bp = Blueprint("convert", __name__)
MAX_EXTRACTED_TEXT = 50 * 1024 * 1024
MAX_TABLE_CELLS = 500_000
MAX_OFFICE_ITEMS = 100_000


def _error(message: str, status: int = 400):
    return jsonify({"error": message}), status


def _safe_excel_text(value) -> str:
    text = "" if value is None else str(value)
    if text.startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def _bounded_dpi() -> int:
    try:
        value = int(request.form.get("dpi", 200))
    except (TypeError, ValueError) as exc:
        raise ValueError("invalid DPI") from exc
    return max(50, min(value, 300))


@convert_bp.route("/api/v1/convert/pdf/img", methods=["POST"])
def pdf_to_img():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    image_format = request.form.get("imageFormat", "png").lower()
    if image_format not in {"png", "jpg", "webp", "tiff"}:
        return _error("unsupported image format")
    color_type = request.form.get("colorType", "color").lower()
    if color_type not in {"color", "grayscale", "blackwhite"}:
        return _error("unsupported color mode")
    try:
        pdf_bytes = files[0].stream.read()
        total = pdf_page_count(pdf_bytes)
        if total < 1:
            return _error("PDF has no pages")
        dpi = _bounded_dpi()
        save_format = "JPEG" if image_format == "jpg" else image_format.upper()
        mime = {"jpg": "image/jpeg", "tiff": "image/tiff"}.get(image_format, f"image/{image_format}")

        def encoded_pages():
            for index, image in iter_pdf_page_images(pdf_bytes, dpi=dpi):
                converted = None
                try:
                    current = image
                    if color_type == "grayscale":
                        converted = image.convert("L")
                        current = converted
                    elif color_type == "blackwhite":
                        converted = image.convert("1")
                        current = converted
                    buffer = io.BytesIO()
                    options = {"quality": 92, "optimize": True} if save_format == "JPEG" else {}
                    current.save(buffer, format=save_format, **options)
                    yield f"page_{index + 1}.{image_format}", buffer.getvalue()
                finally:
                    if converted is not None:
                        converted.close()
                    image.close()

        if total == 1:
            _name, data = next(encoded_pages())
            return send_file(
                io.BytesIO(data),
                mimetype=mime,
                as_attachment=True,
                download_name=f"page1.{image_format}",
            )
        return send_zip(encoded_pages(), "images.zip")
    except ValueError as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to convert PDF to images")


@convert_bp.route("/api/v1/convert/img/pdf", methods=["POST"])
def img_to_pdf():
    files, error, status = get_files(kind="image")
    if error:
        return _error(error, status)
    color_type = request.form.get("colorType", "color").lower()
    if color_type not in {"color", "grayscale", "blackwhite"}:
        return _error("unsupported color mode")
    try:
        writer = PdfWriter()
        for upload in files:
            upload.stream.seek(0)
            with Image.open(upload.stream) as source:
                image = source.convert("RGB")
                try:
                    if color_type == "grayscale":
                        converted = image.convert("L").convert("RGB")
                        image.close()
                        image = converted
                    elif color_type == "blackwhite":
                        converted = image.convert("1").convert("RGB")
                        image.close()
                        image = converted
                    buffer = io.BytesIO()
                    image.save(buffer, format="PDF", resolution=150)
                    buffer.seek(0)
                    writer.add_page(PdfReader(buffer).pages[0])
                finally:
                    image.close()
        return send_pdf(writer, "converted.pdf")
    except Exception:
        return internal_error("unable to convert images to PDF")


def _draw_lines(canvas, lines, *, font="Helvetica", size=11, margin=50, line_height=15):
    canvas.setFont(font, size)
    y = A4[1] - margin
    count = 0
    for line in lines:
        count += 1
        if count > MAX_OFFICE_ITEMS:
            raise ValueError("document contains too much text")
        if y < margin:
            canvas.showPage()
            canvas.setFont(font, size)
            y = A4[1] - margin
        canvas.drawString(margin, y, str(line)[:500])
        y -= line_height


@convert_bp.route("/api/v1/convert/file/pdf", methods=["POST"])
def office_to_pdf():
    files, error, status = get_files(kind="office_legacy", max_files=1)
    if error:
        return _error(error, status)
    upload = files[0]
    suffix = Path(upload.filename or "").suffix.lower()
    try:
        buffer = io.BytesIO()
        canvas = rl_canvas.Canvas(buffer, pagesize=A4)
        if suffix == ".docx":
            from docx import Document

            document = Document(upload.stream)
            lines = (line for paragraph in document.paragraphs for line in paragraph.text.splitlines() if line.strip())
            _draw_lines(canvas, lines)
        elif suffix == ".xlsx":
            import openpyxl

            workbook = openpyxl.load_workbook(upload.stream, read_only=True, data_only=True)
            try:
                sheet = workbook.active
                lines = (
                    " | ".join(_safe_excel_text(cell) for cell in row)
                    for row in sheet.iter_rows(values_only=True)
                )
                _draw_lines(canvas, lines, size=8, margin=30, line_height=12)
            finally:
                workbook.close()
        elif suffix == ".pptx":
            from pptx import Presentation

            presentation = Presentation(upload.stream)
            lines = []
            for slide in presentation.slides:
                for shape in slide.shapes:
                    if getattr(shape, "has_text_frame", False):
                        lines.extend(paragraph.text for paragraph in shape.text_frame.paragraphs if paragraph.text.strip())
                lines.append("--- Slide ---")
            _draw_lines(canvas, lines, size=10)
        else:
            return _error("unsupported file type")
        canvas.save()
        buffer.seek(0)
        return send_file(buffer, mimetype="application/pdf", as_attachment=True, download_name="converted.pdf")
    except ValueError as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to convert Office document")


def _open_pdf(upload):
    upload.stream.seek(0)
    return pdfplumber.open(upload.stream)


@convert_bp.route("/api/v1/convert/pdf/word", methods=["POST"])
def pdf_to_word():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    try:
        from docx import Document

        document = Document()
        text_bytes = 0
        with _open_pdf(files[0]) as pdf:
            for page_number, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                text_bytes += len(text.encode("utf-8"))
                if text_bytes > MAX_EXTRACTED_TEXT:
                    raise ValueError("extracted text exceeds the safe limit")
                for line in text.splitlines():
                    document.add_paragraph(line)
                if page_number < len(pdf.pages):
                    document.add_page_break()
        buffer = io.BytesIO()
        document.save(buffer)
        buffer.seek(0)
        return send_file(
            buffer,
            mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            as_attachment=True,
            download_name="converted.docx",
        )
    except ValueError as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to convert PDF to Word")


@convert_bp.route("/api/v1/convert/pdf/xlsx", methods=["POST"])
def pdf_to_excel():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    try:
        import openpyxl

        workbook = openpyxl.Workbook(write_only=True)
        sheet = workbook.create_sheet("Extracted")
        cells = 0
        with _open_pdf(files[0]) as pdf:
            for page in pdf.pages:
                for table in page.extract_tables():
                    for row in table:
                        cells += len(row)
                        if cells > MAX_TABLE_CELLS:
                            raise ValueError("extracted table exceeds the safe limit")
                        sheet.append([_safe_excel_text(cell) for cell in row])
                    sheet.append([])
        buffer = io.BytesIO()
        workbook.save(buffer)
        buffer.seek(0)
        return send_file(
            buffer,
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            as_attachment=True,
            download_name="converted.xlsx",
        )
    except ValueError as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to convert PDF to Excel")


@convert_bp.route("/api/v1/convert/pdf/text", methods=["POST"])
def pdf_to_text():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    try:
        parts = []
        total = 0
        with _open_pdf(files[0]) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                total += len(text.encode("utf-8"))
                if total > MAX_EXTRACTED_TEXT:
                    raise ValueError("extracted text exceeds the safe limit")
                if text:
                    parts.append(text)
        return send_file(
            io.BytesIO("\n\n".join(parts).encode("utf-8")),
            mimetype="text/plain; charset=utf-8",
            as_attachment=True,
            download_name="extracted.txt",
        )
    except ValueError as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to extract PDF text")
