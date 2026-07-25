# -*- coding: utf-8 -*-
"""Bookmark inspection, export, and safe replacement routes."""
from __future__ import annotations

import io
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

import fitz
from flask import Blueprint, jsonify, request, send_file
from pypdf import PdfReader, PdfWriter

from utils import get_files, internal_error, page_range_spec, send_pdf

bookmarks_bp = Blueprint("bookmarks", __name__)

MAX_BOOKMARKS = 2_000
MAX_DEPTH = 16
MAX_TITLE_LENGTH = 512
MAX_CANDIDATES = 500


def _error(message: str, status: int = 400):
    return jsonify({"error": message}), status


def _outline_nodes(reader: PdfReader, items: list[Any]) -> list[dict[str, Any]]:
    """Convert pypdf's alternating destination/list outline into JSON-safe nodes."""
    result: list[dict[str, Any]] = []
    previous: dict[str, Any] | None = None
    for item in items:
        if isinstance(item, list):
            if previous is not None:
                previous["children"] = _outline_nodes(reader, item)
            continue
        title = str(getattr(item, "title", "") or "未命名书签").strip()[:MAX_TITLE_LENGTH]
        try:
            page = reader.get_destination_page_number(item) + 1
        except Exception:
            # Non-page actions can exist in an outline. Keep their title visible,
            # but make a valid first-page target when the user saves the tree.
            page = 1
        previous = {"title": title or "未命名书签", "page": max(1, page), "children": []}
        result.append(previous)
    return result


def _read_outline(reader: PdfReader) -> list[dict[str, Any]]:
    try:
        outline = reader.outline
    except Exception:
        outline = []
    return _outline_nodes(reader, outline if isinstance(outline, list) else [])


def _validate_bookmarks(value: Any, total_pages: int) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise ValueError("bookmarks must be an array")
    count = 0

    def visit(nodes: list[Any], depth: int) -> list[dict[str, Any]]:
        nonlocal count
        if depth > MAX_DEPTH:
            raise ValueError(f"bookmark nesting cannot exceed {MAX_DEPTH} levels")
        cleaned: list[dict[str, Any]] = []
        for node in nodes:
            count += 1
            if count > MAX_BOOKMARKS:
                raise ValueError(f"too many bookmarks (max {MAX_BOOKMARKS})")
            if not isinstance(node, dict):
                raise ValueError("each bookmark must be an object")
            title = str(node.get("title", "")).strip()
            if not title:
                raise ValueError("bookmark title is required")
            if len(title) > MAX_TITLE_LENGTH:
                raise ValueError(f"bookmark title is too long (max {MAX_TITLE_LENGTH} characters)")
            page = node.get("page")
            if isinstance(page, bool) or not isinstance(page, int) or not 1 <= page <= total_pages:
                raise ValueError(f"bookmark page must be between 1 and {total_pages}")
            children = node.get("children", [])
            if not isinstance(children, list):
                raise ValueError("bookmark children must be an array")
            cleaned.append({"title": title, "page": page, "children": visit(children, depth + 1)})
        return cleaned

    return visit(value, 1)


def _write_outline(writer: PdfWriter, nodes: list[dict[str, Any]], parent=None) -> None:
    for node in nodes:
        item = writer.add_outline_item(node["title"], node["page"] - 1, parent=parent)
        _write_outline(writer, node["children"], item)


def _copy_metadata(reader: PdfReader, writer: PdfWriter) -> None:
    if not reader.metadata:
        return
    metadata = {
        str(key): str(value)
        for key, value in reader.metadata.items()
        if key and str(key).startswith("/") and value is not None
    }
    if metadata:
        writer.add_metadata(metadata)


def _source_name(upload_name: str, suffix: str) -> str:
    stem = Path(upload_name or "document.pdf").stem or "document"
    return f"{stem}{suffix}"


def _heading_tree(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Use descending font sizes as an explainable, editable outline hierarchy."""
    sizes = sorted({item["size"] for item in candidates}, reverse=True)
    roots: list[dict[str, Any]] = []
    stack: list[tuple[int, dict[str, Any]]] = []
    for item in candidates:
        level = sizes.index(item["size"]) + 1
        node = {"title": item["title"], "page": item["page"], "children": []}
        while stack and stack[-1][0] >= level:
            stack.pop()
        if stack:
            stack[-1][1]["children"].append(node)
        else:
            roots.append(node)
        stack.append((level, node))
    return roots


def _suggest_bookmarks(pdf_bytes: bytes) -> dict[str, Any]:
    try:
        min_size_raw = request.form.get("minSize", "").strip()
        min_size = float(min_size_raw) if min_size_raw else None
        if min_size is not None and not 1 <= min_size <= 200:
            raise ValueError("minSize must be between 1 and 200")
        ignore_raw = request.form.get("ignorePattern", "").strip()
        if len(ignore_raw) > 256:
            raise ValueError("ignorePattern is too long")
        ignored = re.compile(ignore_raw) if ignore_raw else None
    except re.error as exc:
        raise ValueError(f"invalid ignorePattern: {exc.msg}") from exc

    document = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        total_pages = len(document)
        selection = request.form.get("pageNumbers", "").strip()
        indices = page_range_spec(selection, total_pages) if selection else list(range(total_pages))
        if not indices:
            raise ValueError("no valid pages selected")
        lines: list[dict[str, Any]] = []
        size_weights: Counter[float] = Counter()
        for index in indices:
            page = document[index]
            height = max(float(page.rect.height), 1.0)
            for block in page.get_text("dict", sort=True).get("blocks", []):
                if block.get("type") != 0:
                    continue
                for line in block.get("lines", []):
                    spans = [span for span in line.get("spans", []) if str(span.get("text", "")).strip()]
                    if not spans:
                        continue
                    text = "".join(str(span.get("text", "")) for span in spans)
                    text = re.sub(r"\s+", " ", text).strip()
                    if not text:
                        continue
                    primary = max(spans, key=lambda span: float(span.get("size", 0)))
                    size = round(float(primary.get("size", 0)), 1)
                    if size <= 0:
                        continue
                    # Long body lines make a stable baseline even on documents
                    # with decorative headers, captions, or page numbers.
                    if len(text) >= 12:
                        size_weights[size] += len(text)
                    bbox = line.get("bbox", (0, 0, 0, 0))
                    lines.append({
                        "title": text,
                        "page": index + 1,
                        "size": size,
                        "font": str(primary.get("font", ""))[:160],
                        "y": float(bbox[1]) / height,
                    })
        if not lines:
            return {"pages": total_pages, "bookmarks": [], "candidates": [], "analysis": {"baseline_size": None, "threshold": None}}
        baseline = size_weights.most_common(1)[0][0] if size_weights else Counter(item["size"] for item in lines).most_common(1)[0][0]
        threshold = round(min_size if min_size is not None else max(baseline + 0.5, baseline * 1.15), 1)
        occurrences = Counter(item["title"] for item in lines)
        repeated_limit = max(3, len(indices) // 3)
        candidates = []
        for item in lines:
            text = item["title"]
            if item["size"] < threshold or len(text) > MAX_TITLE_LENGTH:
                continue
            if len(text) == 1 or re.fullmatch(r"[\d\W_]+", text):
                continue
            if ignored and ignored.search(text):
                continue
            # Repeated running headers and footers are almost never navigation
            # entries. A repeated title within document content remains eligible.
            if occurrences[text] > repeated_limit and (item["y"] < 0.08 or item["y"] > 0.90):
                continue
            candidates.append(item)
        if len(candidates) > MAX_CANDIDATES:
            raise ValueError(f"too many heading candidates ({len(candidates)}); increase minSize or add an ignorePattern")
        return {
            "pages": total_pages,
            "bookmarks": _heading_tree(candidates),
            "candidates": [{key: item[key] for key in ("title", "page", "size", "font")} for item in candidates],
            "analysis": {"baseline_size": baseline, "threshold": threshold, "selected_pages": len(indices)},
        }
    finally:
        document.close()


@bookmarks_bp.route("/api/v1/bookmarks/inspect", methods=["POST"])
def inspect_bookmarks():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    try:
        reader = PdfReader(files[0].stream, strict=False)
        return jsonify({"pages": len(reader.pages), "bookmarks": _read_outline(reader)})
    except Exception:
        return internal_error("unable to read PDF bookmarks")


@bookmarks_bp.route("/api/v1/bookmarks/export", methods=["POST"])
def export_bookmarks():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    try:
        reader = PdfReader(files[0].stream, strict=False)
        payload = {"version": 1, "pages": len(reader.pages), "bookmarks": _read_outline(reader)}
        data = io.BytesIO(json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"))
        data.seek(0)
        return send_file(data, mimetype="application/json", as_attachment=True,
                         download_name=_source_name(files[0].filename, ".bookmarks.json"))
    except Exception:
        return internal_error("unable to export PDF bookmarks")


@bookmarks_bp.route("/api/v1/bookmarks/suggest", methods=["POST"])
def suggest_bookmarks():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    try:
        return jsonify(_suggest_bookmarks(files[0].stream.read()))
    except ValueError as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to analyze PDF headings")


@bookmarks_bp.route("/api/v1/bookmarks/apply", methods=["POST"])
def apply_bookmarks():
    files, error, status = get_files(max_files=1)
    if error:
        return _error(error, status)
    try:
        raw = request.form.get("bookmarks", "")
        payload = json.loads(raw)
        source = payload.get("bookmarks") if isinstance(payload, dict) else payload
        reader = PdfReader(files[0].stream, strict=False)
        bookmarks = _validate_bookmarks(source, len(reader.pages))
        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        _copy_metadata(reader, writer)
        _write_outline(writer, bookmarks)
        return send_pdf(writer, _source_name(files[0].filename, "_bookmarked.pdf"))
    except json.JSONDecodeError:
        return _error("bookmarks must be valid JSON")
    except ValueError as exc:
        return _error(str(exc))
    except Exception:
        return internal_error("unable to save PDF bookmarks")
