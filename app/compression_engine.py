# -*- coding: utf-8 -*-
"""Quality-aware PDF compression for FantasyCube.

The compressor produces a lossless candidate first, then (when Ghostscript is
available and the PDF contains raster images) several conservative image
candidates.  Every candidate is rendered and compared with the source.  A
lossy result can only win when it passes page/text/visual integrity checks and
provides a meaningful size reduction.
"""
from __future__ import annotations

import difflib
import importlib.util
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable

import fitz
from PIL import Image, ImageChops, ImageFilter, ImageStat

Progress = Callable[..., None]


def _noop_progress(**_fields: Any) -> None:
    return None


def find_ghostscript() -> str | None:
    configured = os.environ.get("FANTASYCUBE_GHOSTSCRIPT_PATH", "").strip()
    if configured:
        candidate = Path(configured).expanduser()
        if candidate.is_file():
            return str(candidate.resolve())
    for name in ("gs", "gswin64c", "gswin32c"):
        found = shutil.which(name)
        if found:
            return found
    extras: list[Path] = [Path("/opt/homebrew/bin/gs"), Path("/usr/local/bin/gs")]
    for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)"):
        base = os.environ.get(variable)
        if not base:
            continue
        root = Path(base) / "gs"
        if root.exists():
            extras.extend(sorted(root.glob("gs*/bin/gswin64c.exe"), reverse=True))
            extras.extend(sorted(root.glob("gs*/bin/gswin32c.exe"), reverse=True))
    for path in extras:
        if path.is_file():
            return str(path.resolve())
    return None


def compression_capabilities() -> dict[str, Any]:
    ghostscript = find_ghostscript()
    return {
        "ghostscript": ghostscript,
        "pikepdf": importlib.util.find_spec("pikepdf") is not None,
        "smart_compression": bool(ghostscript),
        "lossless_compression": True,
        "quality_guard": True,
    }


def _document_inventory(path: Path) -> dict[str, Any]:
    doc = fitz.open(str(path))
    try:
        if doc.needs_pass:
            raise ValueError("加密 PDF 请先解密后再压缩")
        image_xrefs: set[int] = set()
        image_pixels = 0
        text_chars = 0
        effective_dpi: list[float] = []
        image_pages = 0
        for page in doc:
            text_chars += len(page.get_text("text") or "")
            page_has_image = False
            for image in page.get_images(full=True):
                try:
                    xref = int(image[0])
                    width = int(image[2])
                    height = int(image[3])
                except (TypeError, ValueError, IndexError):
                    continue
                page_has_image = True
                if xref not in image_xrefs:
                    image_xrefs.add(xref)
                    image_pixels += max(0, width) * max(0, height)
                try:
                    for rect in page.get_image_rects(xref):
                        if rect.width > 1 and rect.height > 1:
                            effective_dpi.append(max(width * 72 / rect.width, height * 72 / rect.height))
                except Exception:
                    pass
            if page_has_image:
                image_pages += 1
        return {
            "pages": doc.page_count,
            "images": len(image_xrefs),
            "image_pages": image_pages,
            "image_pixels": image_pixels,
            "text_chars": text_chars,
            "max_effective_dpi": round(max(effective_dpi), 1) if effective_dpi else None,
            "average_effective_dpi": round(sum(effective_dpi) / len(effective_dpi), 1) if effective_dpi else None,
        }
    finally:
        doc.close()


def _lossless_optimize(source: Path, target: Path) -> str:
    if importlib.util.find_spec("pikepdf"):
        import pikepdf

        with pikepdf.open(str(source), suppress_warnings=True) as pdf:
            save_args: dict[str, Any] = {
                "compress_streams": True,
                "recompress_flate": True,
                "linearize": False,
            }
            try:
                save_args["object_stream_mode"] = pikepdf.ObjectStreamMode.generate
            except Exception:
                pass
            pdf.save(str(target), **save_args)
        return "pikepdf/qpdf 无损优化"

    doc = fitz.open(str(source))
    try:
        if doc.needs_pass:
            raise ValueError("加密 PDF 请先解密后再压缩")
        doc.save(
            str(target),
            garbage=4,
            clean=True,
            deflate=True,
            deflate_images=True,
            deflate_fonts=True,
            linear=False,
        )
    finally:
        doc.close()
    return "PyMuPDF 无损优化"


def _ghostscript_candidate(
    source: Path,
    target: Path,
    *,
    dpi: int,
    qfactor: float,
    passthrough_jpeg: bool,
    timeout: int,
) -> str:
    gs = find_ghostscript()
    if not gs:
        raise RuntimeError("未检测到 Ghostscript")

    # Distiller QFactor: lower values retain more JPEG detail.  4:4:4 sampling
    # avoids colored fringes around small text and diagrams.
    distiller = (
        "<< "
        f"/ColorImageDict << /QFactor {qfactor:.3f} /Blend 1 /HSamples [1 1 1 1] /VSamples [1 1 1 1] >> "
        f"/GrayImageDict << /QFactor {qfactor:.3f} /Blend 1 /HSamples [1 1 1 1] /VSamples [1 1 1 1] >> "
        ">> setdistillerparams"
    )
    command = [
        gs,
        "-q",
        "-dBATCH",
        "-dNOPAUSE",
        "-dSAFER",
        "-sDEVICE=pdfwrite",
        "-dCompatibilityLevel=1.7",
        "-dAutoRotatePages=/None",
        "-dCompressFonts=true",
        "-dSubsetFonts=true",
        "-dCompressStreams=true",
        "-dDetectDuplicateImages=true",
        "-dPreserveAnnots=true",
        "-dPreserveMarkedContent=true",
        "-dDownsampleColorImages=true",
        "-dColorImageDownsampleType=/Bicubic",
        f"-dColorImageResolution={int(dpi)}",
        "-dColorImageDownsampleThreshold=1.35",
        "-dDownsampleGrayImages=true",
        "-dGrayImageDownsampleType=/Bicubic",
        f"-dGrayImageResolution={int(dpi)}",
        "-dGrayImageDownsampleThreshold=1.35",
        "-dDownsampleMonoImages=true",
        "-dMonoImageDownsampleType=/Subsample",
        "-dMonoImageResolution=600",
        "-dMonoImageDownsampleThreshold=1.5",
        "-dAutoFilterColorImages=false",
        "-dColorImageFilter=/DCTEncode",
        "-dAutoFilterGrayImages=false",
        "-dGrayImageFilter=/DCTEncode",
        f"-dPassThroughJPEGImages={'true' if passthrough_jpeg else 'false'}",
        f"-dPassThroughJPXImages={'true' if passthrough_jpeg else 'false'}",
        f"-sOutputFile={target}",
        "-c",
        distiller,
        "-f",
        str(source),
    ]
    completed = subprocess.run(
        command,
        cwd=str(source.parent),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=max(30, int(timeout)),
        check=False,
    )
    if completed.returncode != 0 or not target.exists() or target.stat().st_size < 32:
        details = (completed.stdout or "Ghostscript 未生成输出")[-1800:]
        raise RuntimeError(f"Ghostscript 压缩失败：{details}")
    return "Ghostscript 自适应图像压缩"


def _sample_indices(document: fitz.Document, limit: int = 7) -> list[int]:
    page_count = document.page_count
    if page_count <= 0:
        return []
    if page_count <= limit:
        return list(range(page_count))
    values = {0, page_count - 1}
    # Image-heavy pages are the most likely to reveal downsampling artifacts,
    # so include them before filling the remaining evenly spaced samples.
    ranked_images = sorted(
        range(page_count),
        key=lambda index: len(document[index].get_images(full=True)),
        reverse=True,
    )
    for index in ranked_images[: min(3, limit - len(values))]:
        if document[index].get_images(full=True):
            values.add(index)
    for position in range(1, limit - 1):
        if len(values) >= limit:
            break
        values.add(round((page_count - 1) * position / (limit - 1)))
    return sorted(values)


def _render_rgb(doc: fitz.Document, page_index: int, dpi: int = 120) -> Image.Image:
    page = doc[page_index]
    scale = max(0.5, dpi / 72.0)
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), colorspace=fitz.csRGB, alpha=False)
    image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    max_side = max(image.size)
    if max_side > 1100:
        ratio = 1100 / max_side
        image = image.resize(
            (max(1, round(image.width * ratio)), max(1, round(image.height * ratio))),
            Image.Resampling.LANCZOS,
        )
    return image


def _global_ssim(first: Image.Image, second: Image.Image) -> float:
    if first.size != second.size:
        second = second.resize(first.size, Image.Resampling.LANCZOS)
    if first.mode != "L":
        first = first.convert("L")
    if second.mode != "L":
        second = second.convert("L")
    a = first.tobytes()
    b = second.tobytes()
    count = len(a)
    if not count or count != len(b):
        return 0.0
    sum_a = sum(a)
    sum_b = sum(b)
    sum_aa = sum(value * value for value in a)
    sum_bb = sum(value * value for value in b)
    sum_ab = sum(x * y for x, y in zip(a, b))
    mean_a = sum_a / count
    mean_b = sum_b / count
    var_a = max(0.0, sum_aa / count - mean_a * mean_a)
    var_b = max(0.0, sum_bb / count - mean_b * mean_b)
    covariance = sum_ab / count - mean_a * mean_b
    c1 = (0.01 * 255) ** 2
    c2 = (0.03 * 255) ** 2
    denominator = (mean_a * mean_a + mean_b * mean_b + c1) * (var_a + var_b + c2)
    if denominator <= 0:
        return 1.0 if a == b else 0.0
    value = ((2 * mean_a * mean_b + c1) * (2 * covariance + c2)) / denominator
    return max(0.0, min(1.0, value))


def _color_fidelity(first: Image.Image, second: Image.Image) -> float:
    if first.size != second.size:
        second = second.resize(first.size, Image.Resampling.LANCZOS)
    if first.mode != "RGB":
        first = first.convert("RGB")
    if second.mode != "RGB":
        second = second.convert("RGB")
    mean = ImageStat.Stat(ImageChops.difference(first, second)).mean
    normalized = (sum(mean) / max(1, len(mean))) / 255.0
    return max(0.0, min(1.0, 1.0 - normalized))


def _page_visual_score(first: Image.Image, second: Image.Image) -> dict[str, float]:
    first_gray = first.convert("L")
    second_gray = second.convert("L")
    luminance = _global_ssim(first_gray, second_gray)
    edges = _global_ssim(first_gray.filter(ImageFilter.FIND_EDGES), second_gray.filter(ImageFilter.FIND_EDGES))
    color = _color_fidelity(first, second)
    combined = max(0.0, min(1.0, luminance * 0.72 + edges * 0.20 + color * 0.08))
    return {"combined": combined, "luminance": luminance, "edges": edges, "color": color}


def _normalized_text(page: fitz.Page) -> str:
    return re.sub(r"\s+", "", page.get_text("text") or "")[:16000]


def compare_visual_quality(source: Path, candidate: Path, *, sample_limit: int = 7) -> dict[str, Any]:
    original = fitz.open(str(source))
    compressed = fitz.open(str(candidate))
    try:
        if original.page_count != compressed.page_count:
            return {"score": 0.0, "pages": [], "text_similarity": 0.0, "reason": "页数发生变化"}
        indices = _sample_indices(original, sample_limit)
        page_scores: list[float] = []
        luminance_scores: list[float] = []
        edge_scores: list[float] = []
        color_scores: list[float] = []
        text_scores: list[float] = []
        for index in indices:
            source_page = original[index]
            candidate_page = compressed[index]
            source_rect = source_page.rect
            candidate_rect = candidate_page.rect
            if abs(source_rect.width - candidate_rect.width) > 0.5 or abs(source_rect.height - candidate_rect.height) > 0.5:
                return {"score": 0.0, "pages": [index + 1], "text_similarity": 0.0, "reason": "页面尺寸发生变化"}
            first = _render_rgb(original, index)
            second = _render_rgb(compressed, index)
            metrics = _page_visual_score(first, second)
            page_scores.append(metrics["combined"])
            luminance_scores.append(metrics["luminance"])
            edge_scores.append(metrics["edges"])
            color_scores.append(metrics["color"])
            source_text = _normalized_text(source_page)
            candidate_text = _normalized_text(candidate_page)
            if source_text:
                if source_text == candidate_text:
                    text_scores.append(1.0)
                else:
                    text_scores.append(difflib.SequenceMatcher(None, source_text, candidate_text).ratio())
        visual = min(page_scores) if page_scores else 1.0
        text_similarity = min(text_scores) if text_scores else 1.0
        if text_similarity < 0.98:
            visual = min(visual, text_similarity)
        return {
            "score": round(visual * 100, 3),
            "average_score": round((sum(page_scores) / len(page_scores) if page_scores else 1.0) * 100, 3),
            "luminance_score": round((min(luminance_scores) if luminance_scores else 1.0) * 100, 3),
            "edge_score": round((min(edge_scores) if edge_scores else 1.0) * 100, 3),
            "color_score": round((min(color_scores) if color_scores else 1.0) * 100, 3),
            "pages": [index + 1 for index in indices],
            "text_similarity": round(text_similarity * 100, 3),
            "reason": "",
        }
    finally:
        original.close()
        compressed.close()


def _profile_candidates(profile: str, inventory: dict[str, Any]) -> list[dict[str, Any]]:
    if profile == "balanced":
        items = [
            {"name": "高清 220 DPI", "dpi": 220, "qfactor": 0.16, "passthrough": True},
            {"name": "高清 180 DPI", "dpi": 180, "qfactor": 0.24, "passthrough": False},
            {"name": "清晰 160 DPI", "dpi": 160, "qfactor": 0.30, "passthrough": False},
        ]
    elif profile == "strong":
        items = [
            {"name": "清晰 180 DPI", "dpi": 180, "qfactor": 0.24, "passthrough": True},
            {"name": "紧凑 150 DPI", "dpi": 150, "qfactor": 0.34, "passthrough": False},
            {"name": "轻量 120 DPI", "dpi": 120, "qfactor": 0.46, "passthrough": False},
        ]
    else:
        items = [
            {"name": "近无损 300 DPI", "dpi": 300, "qfactor": 0.08, "passthrough": True},
            {"name": "超清 240 DPI", "dpi": 240, "qfactor": 0.13, "passthrough": True},
            {"name": "高清 200 DPI", "dpi": 200, "qfactor": 0.19, "passthrough": False},
        ]

    # Avoid wasting time on several targets far above the source's actual
    # effective resolution.  Keep at least two candidates for image PDFs so a
    # recompression option is still evaluated.
    maximum = inventory.get("max_effective_dpi")
    if isinstance(maximum, (int, float)) and maximum > 0:
        useful = [item for item in items if item["dpi"] <= maximum * 1.15]
        if len(useful) >= 2:
            return useful
    return items


def compress_pdf_quality_aware(
    source: Path,
    target: Path,
    *,
    profile: str = "smart",
    quality_floor: float = 99.0,
    timeout: int = 900,
    progress: Progress | None = None,
) -> dict[str, Any]:
    """Compress *source* into *target* and return a detailed selection report."""
    update = progress or _noop_progress
    profile = str(profile or "smart").lower()
    if profile not in {"lossless", "smart", "balanced", "strong"}:
        profile = "smart"
    quality_floor = max(90.0, min(float(quality_floor), 100.0))
    workspace = target.parent / f".{target.stem}-candidates"
    workspace.mkdir(parents=True, exist_ok=True)
    inventory = _document_inventory(source)
    source_size = source.stat().st_size
    if source_size < 32:
        raise ValueError("PDF 文件为空或无效")

    candidates: list[dict[str, Any]] = [
        {
            "name": "保留原文件",
            "engine": "原始文件",
            "path": source,
            "size": source_size,
            "quality": 100.0,
            "accepted": True,
            "lossless": True,
            "reason": "原始基线",
        }
    ]
    try:
        update(progress=10, message="正在执行无损结构优化")
        lossless = workspace / "lossless.pdf"
        try:
            engine = _lossless_optimize(source, lossless)
            quality = compare_visual_quality(source, lossless)
            candidates.append({
                "name": "无损结构优化",
                "engine": engine,
                "path": lossless,
                "size": lossless.stat().st_size,
                "quality": quality["score"],
                "quality_details": quality,
                "accepted": quality["score"] >= 99.99,
                "lossless": True,
                "reason": "不重采样图片",
            })
        except Exception as exc:
            candidates.append({"name": "无损结构优化", "engine": "unavailable", "size": None, "quality": None, "accepted": False, "lossless": True, "reason": str(exc)})

        gs = find_ghostscript()
        should_try_lossy = profile != "lossless" and bool(gs) and inventory["images"] > 0
        if should_try_lossy:
            profile_items = _profile_candidates(profile, inventory)
            per_candidate_timeout = max(30, int(timeout / max(1, len(profile_items))))
            for index, item in enumerate(profile_items):
                update(
                    progress=25 + int((index / max(1, len(profile_items))) * 55),
                    message=f"正在生成候选方案：{item['name']}",
                )
                candidate_path = workspace / f"gs-{item['dpi']}.pdf"
                try:
                    engine = _ghostscript_candidate(
                        source,
                        candidate_path,
                        dpi=int(item["dpi"]),
                        qfactor=float(item["qfactor"]),
                        passthrough_jpeg=bool(item["passthrough"]),
                        timeout=per_candidate_timeout,
                    )
                    update(progress=35 + int((index / max(1, len(profile_items))) * 55), message=f"正在校验清晰度：{item['name']}")
                    quality = compare_visual_quality(source, candidate_path)
                    candidate_size = candidate_path.stat().st_size
                    savings = ((source_size - candidate_size) / source_size * 100) if source_size else 0.0
                    accepted = quality["score"] >= quality_floor and savings >= 1.0
                    reason = "通过清晰度门槛"
                    if quality["score"] < quality_floor:
                        reason = f"低于 {quality_floor:.1f}% 清晰度门槛"
                    elif savings < 1.0:
                        reason = "体积收益不足 1%，保留无损结果更合适"
                    candidates.append({
                        "name": item["name"],
                        "engine": engine,
                        "path": candidate_path,
                        "size": candidate_size,
                        "quality": quality["score"],
                        "quality_details": quality,
                        "accepted": accepted,
                        "lossless": False,
                        "reason": reason,
                        "dpi": item["dpi"],
                        "qfactor": item["qfactor"],
                        "jpeg_passthrough": item["passthrough"],
                        "savings_percent": round(savings, 2),
                    })
                except Exception as exc:
                    candidates.append({
                        "name": item["name"],
                        "engine": "Ghostscript",
                        "size": None,
                        "quality": None,
                        "accepted": False,
                        "lossless": False,
                        "reason": str(exc),
                        "dpi": item["dpi"],
                    })
        elif profile != "lossless" and inventory["images"] > 0 and not gs:
            candidates.append({
                "name": "智能图像压缩",
                "engine": "Ghostscript",
                "size": None,
                "quality": None,
                "accepted": False,
                "lossless": False,
                "reason": "未安装 Ghostscript，已自动使用无损优化",
            })

        update(progress=90, message="正在选择体积最小且通过清晰度校验的结果")
        accepted = [item for item in candidates if item.get("accepted") and item.get("size") is not None]
        selected = min(accepted, key=lambda item: int(item["size"]))

        # If a lossy candidate only improves marginally over the best lossless
        # output, prefer the lossless file.  This keeps invisible quality loss
        # from being traded for a negligible number on the progress card.
        lossless_candidates = [item for item in accepted if item.get("lossless")]
        if not selected.get("lossless") and lossless_candidates:
            best_lossless = min(lossless_candidates, key=lambda item: int(item["size"]))
            advantage = (int(best_lossless["size"]) - int(selected["size"])) / source_size * 100
            if advantage < 2.0:
                selected = best_lossless

        selected_path = Path(selected["path"])
        if selected_path.resolve() != target.resolve():
            shutil.copy2(selected_path, target)

        output_size = target.stat().st_size
        saved = max(0, source_size - output_size)
        savings_percent = (saved / source_size * 100) if source_size else 0.0
        public_candidates = [
            {key: value for key, value in item.items() if key != "path"}
            for item in candidates
        ]
        return {
            "profile": profile,
            "quality_floor": round(quality_floor, 2),
            "engine": selected["engine"],
            "selected": selected["name"],
            "selected_lossless": bool(selected.get("lossless")),
            "input_size": source_size,
            "output_size": output_size,
            "saved_bytes": saved,
            "savings_percent": round(savings_percent, 2),
            "visual_score": round(float(selected.get("quality") or 100.0), 3),
            "inventory": inventory,
            "ghostscript_available": bool(gs),
            "candidates": public_candidates,
        }
    finally:
        shutil.rmtree(workspace, ignore_errors=True)
