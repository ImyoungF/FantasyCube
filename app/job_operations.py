# -*- coding: utf-8 -*-
"""Isolated heavy operations used by FantasyCube background workers."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import zipfile
from pathlib import Path
from functools import lru_cache
from typing import Any, Callable

import fitz

from compression_engine import compress_pdf_quality_aware, compression_capabilities

Progress = Callable[..., None]


def _safe_stem(name: str, fallback: str = "document") -> str:
    stem = Path(name).stem
    stem = re.sub(r"[^\w\-\u4e00-\u9fff]+", "_", stem, flags=re.UNICODE).strip("._")
    return stem[:100] or fallback


def _load_manifest(path: Path) -> list[dict[str, str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    files = data.get("files") or []
    if not isinstance(files, list) or not files:
        raise ValueError("任务输入清单为空")
    result = []
    for item in files:
        file_path = Path(str(item.get("path", "")))
        if not file_path.exists():
            raise FileNotFoundError(f"任务输入已丢失：{file_path.name}")
        result.append({"name": str(item.get("name") or file_path.name), "path": str(file_path)})
    return result


def _parse_pages(value: Any, total: int) -> set[int]:
    if value is None or str(value).strip().lower() in {"", "all"}:
        return set(range(total))
    pages: set[int] = set()
    for token in re.split(r"[,;\s]+", str(value).strip()):
        if not token:
            continue
        try:
            if "-" in token:
                start, end = token.split("-", 1)
                a, b = int(start) - 1, int(end) - 1
                if a > b:
                    a, b = b, a
                pages.update(i for i in range(max(0, a), min(total - 1, b) + 1))
            else:
                index = int(token) - 1
                if 0 <= index < total:
                    pages.add(index)
        except ValueError:
            continue
    return pages


def inspect_privacy_pdf(path: Path) -> dict[str, Any]:
    """Return a conservative, human-readable privacy inventory."""
    doc = fitz.open(str(path))
    try:
        metadata = {k: v for k, v in (doc.metadata or {}).items() if v}
        annotations = links = widgets = 0
        for page in doc:
            annotations += sum(1 for _ in (page.annots() or []))
            links += len(page.get_links() or [])
            widgets += sum(1 for _ in (page.widgets() or []))
        attachments = len(doc.embfile_names() or []) if hasattr(doc, "embfile_names") else 0
        xmp = bool(doc.get_xml_metadata()) if hasattr(doc, "get_xml_metadata") else False
        report = {
            "pages": doc.page_count,
            "metadata": metadata,
            "metadata_fields": len(metadata),
            "xmp_metadata": xmp,
            "annotations": annotations,
            "links": links,
            "form_fields": widgets,
            "attachments": attachments,
            "javascript": 0,
            "open_actions": 0,
            "optional_content": 0,
        }
    finally:
        doc.close()

    if importlib.util.find_spec("pikepdf"):
        try:
            import pikepdf
            with pikepdf.open(str(path), suppress_warnings=True) as pdf:
                root = pdf.Root
                names = root.get("/Names", None)
                report["javascript"] = int(bool(names and "/JavaScript" in names)) + int("/AA" in root)
                report["open_actions"] = int("/OpenAction" in root)
                report["optional_content"] = int("/OCProperties" in root)
                if names and "/EmbeddedFiles" in names:
                    report["attachments"] = max(report["attachments"], 1)
        except Exception:
            pass
    report["risk_total"] = (
        report["metadata_fields"] + int(report["xmp_metadata"]) + report["annotations"] +
        report["links"] + report["form_fields"] + report["attachments"] +
        report["javascript"] + report["open_actions"] + report["optional_content"]
    )
    return report


def _sanitize_with_pikepdf(source: Path, target: Path, options: dict[str, Any]) -> dict[str, int]:
    import pikepdf

    counts = inspect_privacy_pdf(source)
    with pikepdf.open(str(source), suppress_warnings=True) as pdf:
        root = pdf.Root
        if options.get("metadata", True):
            # Removing the trailer entry is stronger than clearing the mapped
            # dictionary: some PDFs keep the original indirect /Info object.
            if "/Info" in pdf.trailer:
                del pdf.trailer["/Info"]
            if "/Metadata" in root:
                del root["/Metadata"]
        if options.get("attachments", True):
            names = root.get("/Names", None)
            if names and "/EmbeddedFiles" in names:
                del names["/EmbeddedFiles"]
        if options.get("javascript", True):
            names = root.get("/Names", None)
            if names and "/JavaScript" in names:
                del names["/JavaScript"]
            for key in ("/OpenAction", "/AA"):
                if key in root:
                    del root[key]
        if options.get("layers", True) and "/OCProperties" in root:
            del root["/OCProperties"]
        if options.get("forms", True) and "/AcroForm" in root:
            del root["/AcroForm"]
        for page in pdf.pages:
            if "/Annots" in page.obj:
                kept = pikepdf.Array()
                for reference in page.obj["/Annots"]:
                    try:
                        subtype = str(reference.get("/Subtype", ""))
                    except Exception:
                        subtype = ""
                    remove = (
                        (subtype == "/Link" and options.get("links", False))
                        or (subtype == "/Widget" and options.get("forms", True))
                        or (subtype not in {"/Link", "/Widget"} and options.get("annotations", True))
                    )
                    if not remove:
                        kept.append(reference)
                if kept:
                    page.obj["/Annots"] = kept
                else:
                    del page.obj["/Annots"]
            if options.get("javascript", True) and "/AA" in page.obj:
                del page.obj["/AA"]
        pdf.save(
            str(target),
            compress_streams=True,
            recompress_flate=True,
            object_stream_mode=pikepdf.ObjectStreamMode.generate,
        )
    return counts


def _sanitize_with_fitz(source: Path, target: Path, options: dict[str, Any]) -> dict[str, int]:
    counts = inspect_privacy_pdf(source)
    doc = fitz.open(str(source))
    try:
        if options.get("metadata", True):
            doc.set_metadata({})
            if hasattr(doc, "del_xml_metadata"):
                try:
                    doc.del_xml_metadata()
                except Exception:
                    pass
        if options.get("attachments", True) and hasattr(doc, "embfile_names"):
            for name in list(doc.embfile_names() or []):
                try:
                    doc.embfile_del(name)
                except Exception:
                    pass
        for page in doc:
            if options.get("annotations", True):
                for annot in list(page.annots() or []):
                    try:
                        page.delete_annot(annot)
                    except Exception:
                        pass
            if options.get("forms", True):
                for widget in list(page.widgets() or []):
                    try:
                        page.delete_widget(widget)
                    except Exception:
                        pass
            if options.get("links", True):
                for link in list(page.get_links() or []):
                    try:
                        page.delete_link(link)
                    except Exception:
                        pass
        doc.save(str(target), garbage=4, clean=True, deflate=True, deflate_images=True, deflate_fonts=True)
    finally:
        doc.close()
    return counts


def privacy_clean(source: Path, target: Path, options: dict[str, Any]) -> dict[str, Any]:
    if importlib.util.find_spec("pikepdf"):
        before = _sanitize_with_pikepdf(source, target, options)
        engine = "pikepdf/qpdf"
    else:
        before = _sanitize_with_fitz(source, target, options)
        engine = "PyMuPDF fallback"
    after = inspect_privacy_pdf(target)
    return {"engine": engine, "before": before, "after": after, "removed": max(0, before["risk_total"] - after["risk_total"])}


def privacy_clean_job(job: dict[str, Any], update: Progress) -> tuple[Path, str, str, str, dict[str, Any]]:
    source = Path(job["input_path"])
    target = source.parent / "privacy-clean.pdf"
    update(progress=15, message="正在扫描文档中的隐私数据")
    report = privacy_clean(source, target, job["params"])
    update(progress=90, message="正在复核清理结果")
    return target, f"clean_{_safe_stem(job['original_name'])}.pdf", "application/pdf", f"隐私清理完成，移除 {report['removed']} 项潜在数据", report


def _apply_rotate(source: Path, target: Path, params: dict[str, Any]) -> None:
    angle = int(params.get("angle", 90)) % 360
    doc = fitz.open(str(source))
    try:
        selected = _parse_pages(params.get("pages", "all"), doc.page_count)
        for index, page in enumerate(doc):
            if index in selected:
                page.set_rotation((page.rotation + angle) % 360)
        doc.save(str(target), garbage=3, deflate=True)
    finally:
        doc.close()


def _apply_remove_blanks(source: Path, target: Path, _params: dict[str, Any]) -> None:
    doc = fitz.open(str(source))
    output = fitz.open()
    try:
        for index, page in enumerate(doc):
            if page.get_text("text").strip() or page.get_images(full=True) or page.get_drawings():
                output.insert_pdf(doc, from_page=index, to_page=index)
        if output.page_count == 0:
            raise ValueError("所有页面均被识别为空白页")
        output.save(str(target), garbage=3, deflate=True)
    finally:
        output.close()
        doc.close()


def _apply_page_numbers(source: Path, target: Path, params: dict[str, Any]) -> None:
    doc = fitz.open(str(source))
    try:
        start = int(params.get("start", 1))
        size = max(6, min(int(params.get("fontSize", 11)), 72))
        position = str(params.get("position", "bottom"))
        for index, page in enumerate(doc):
            rect = page.rect
            y = rect.height - size - 18 if position == "bottom" else 18
            box = fitz.Rect(0, y, rect.width, min(rect.height, y + size + 8))
            page.insert_textbox(box, str(start + index), fontsize=size, fontname="helv", align=1, color=(0.35, 0.39, 0.46))
        doc.save(str(target), garbage=3, deflate=True)
    finally:
        doc.close()


def _hex_color(value: str) -> tuple[float, float, float]:
    value = str(value or "#5b6b84").lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", value):
        value = "5b6b84"
    return tuple(int(value[i:i+2], 16) / 255 for i in (0, 2, 4))


def _apply_watermark(source: Path, target: Path, params: dict[str, Any]) -> None:
    text = str(params.get("text") or "机密文件")[:100]
    size = max(12, min(int(params.get("fontSize", 42)), 120))
    opacity = max(0.05, min(float(params.get("opacity", 0.22)), 0.9))
    color = _hex_color(params.get("color", "#64748b"))
    doc = fitz.open(str(source))
    try:
        fontname = "china-s" if any(ord(char) > 127 for char in text) else "helv"
        for page in doc:
            rect = page.rect
            box_height = min(rect.height * 0.28, max(size * 2.2, 72))
            box = fitz.Rect(24, (rect.height - box_height) / 2, max(25, rect.width - 24), (rect.height + box_height) / 2)
            page.insert_textbox(
                box, text, fontsize=size, fontname=fontname, align=1,
                color=color, fill_opacity=opacity, overlay=True,
            )
        doc.save(str(target), garbage=3, deflate=True)
    finally:
        doc.close()


def _apply_compress(source: Path, target: Path, params: dict[str, Any]) -> dict[str, Any]:
    return compress_pdf_quality_aware(
        source,
        target,
        profile=str(params.get("profile", "smart")),
        quality_floor=float(params.get("quality_floor", params.get("qualityFloor", 99.0))),
        timeout=max(60, int(params.get("timeout", 900))),
    )


def compress_job(job: dict[str, Any], update: Progress) -> tuple[Path, str, str, str, dict[str, Any]]:
    source = Path(job["input_path"])
    target = source.parent / "compressed.pdf"
    report = compress_pdf_quality_aware(
        source,
        target,
        profile=str(job["params"].get("profile", "smart")),
        quality_floor=float(job["params"].get("quality_floor", 99.0)),
        timeout=max(60, int(job["params"].get("timeout", 900))),
        progress=update,
    )
    saved = report["savings_percent"]
    if saved >= 0.5:
        message = f"压缩完成，体积减少 {saved:.1f}%，清晰度评分 {report['visual_score']:.2f}%"
    else:
        message = "原文件已接近最优，已保留清晰度更高的结果"
    return target, f"compressed_{_safe_stem(job['original_name'])}.pdf", "application/pdf", message, report


def apply_workflow(source: Path, output: Path, steps: list[dict[str, Any]], workspace: Path, update: Progress, base_progress: int, span: int) -> list[dict[str, Any]]:
    if not steps:
        shutil.copy2(source, output)
        return []
    current = source
    report = []
    handlers = {
        "rotate": _apply_rotate,
        "remove_blanks": _apply_remove_blanks,
        "page_numbers": _apply_page_numbers,
        "watermark": _apply_watermark,
    }
    for index, step in enumerate(steps):
        step_type = str(step.get("type", ""))
        params = step.get("params") if isinstance(step.get("params"), dict) else {}
        target = output if index == len(steps) - 1 else workspace / f"step-{index:02d}.pdf"
        progress = base_progress + int((index / max(1, len(steps))) * span)
        update(progress=progress, message=f"正在执行步骤 {index + 1}/{len(steps)}：{step_type}")
        if step_type == "privacy_clean":
            details = privacy_clean(current, target, params)
        elif step_type == "compress":
            details = _apply_compress(current, target, params)
        elif step_type in handlers:
            handlers[step_type](current, target, params)
            details = {"ok": True}
        else:
            raise ValueError(f"不支持的工作流步骤：{step_type}")
        report.append({"type": step_type, "details": details})
        current = target
    return report


def workflow_job(job: dict[str, Any], update: Progress) -> tuple[Path, str, str, str, dict[str, Any]]:
    manifest = _load_manifest(Path(job["input_path"]))
    steps = job["params"].get("steps") or []
    if not isinstance(steps, list) or not steps:
        raise ValueError("工作流至少需要一个处理步骤")
    job_dir = Path(job["input_path"]).parent
    output_dir = job_dir / "outputs"
    output_dir.mkdir(exist_ok=True)
    results = []
    for file_index, item in enumerate(manifest):
        source = Path(item["path"])
        output = output_dir / f"{_safe_stem(item['name'])}_processed.pdf"
        base = 5 + int((file_index / len(manifest)) * 85)
        span = max(5, int(80 / len(manifest)))
        workspace = job_dir / f"work-{file_index:03d}"
        workspace.mkdir(exist_ok=True)
        report = apply_workflow(source, output, steps, workspace, update, base, span)
        results.append({"input": item["name"], "output": output.name, "steps": report})
    archive = job_dir / "workflow-results.zip"
    update(progress=94, message="正在打包批量处理结果")
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(output_dir.glob("*.pdf")):
            bundle.write(path, arcname=path.name)
        bundle.writestr("workflow-report.json", json.dumps({"files": results, "steps": steps}, ensure_ascii=False, indent=2))
    return archive, "workflow-results.zip", "application/zip", f"批量工作流完成，共处理 {len(results)} 个文件", {"files": results, "steps": steps}


def page_edit_job(job: dict[str, Any], update: Progress) -> tuple[Path, str, str, str, dict[str, Any]]:
    manifest = _load_manifest(Path(job["input_path"]))
    plan = job["params"].get("plan") or []
    if not isinstance(plan, list) or not plan:
        raise ValueError("页面编辑计划为空")
    sources = [fitz.open(item["path"]) for item in manifest]
    output = fitz.open()
    try:
        for index, item in enumerate(plan):
            update(progress=8 + int((index / len(plan)) * 82), message=f"正在生成页面 {index + 1}/{len(plan)}")
            if item.get("blank"):
                blank = item.get("blank") or {}
                page = output.new_page(width=float(blank.get("width", 595)), height=float(blank.get("height", 842)))
            else:
                source_index = int(item.get("source", 0))
                page_index = int(item.get("page", 0))
                if not (0 <= source_index < len(sources)):
                    raise ValueError("页面来源超出范围")
                source = sources[source_index]
                if not (0 <= page_index < source.page_count):
                    raise ValueError("页面编号超出范围")
                output.insert_pdf(source, from_page=page_index, to_page=page_index)
                page = output[-1]
            crop = item.get("crop")
            if isinstance(crop, dict):
                x = max(0.0, min(float(crop.get("x", 0)), 1.0))
                y = max(0.0, min(float(crop.get("y", 0)), 1.0))
                w = max(0.01, min(float(crop.get("w", 1)), 1.0 - x))
                h = max(0.01, min(float(crop.get("h", 1)), 1.0 - y))
                # The UI crop overlay is expressed in the page's currently
                # rendered orientation. Map it back into unrotated PDF page
                # coordinates before applying any additional rotation.
                display = page.rect
                selected = fitz.Rect(
                    display.x0 + x * display.width,
                    display.y0 + y * display.height,
                    display.x0 + (x + w) * display.width,
                    display.y0 + (y + h) * display.height,
                )
                local = selected * page.derotation_matrix
                base = page.cropbox
                mapped = fitz.Rect(
                    base.x0 + local.x0,
                    base.y0 + local.y0,
                    base.x0 + local.x1,
                    base.y0 + local.y1,
                ) & base
                if mapped.width < 1 or mapped.height < 1:
                    raise ValueError("裁剪区域过小")
                page.set_cropbox(mapped)
            rotation = int(item.get("rotation", 0)) % 360
            if rotation:
                page.set_rotation((page.rotation + rotation) % 360)
        target = Path(job["input_path"]).parent / "edited.pdf"
        output.save(str(target), garbage=4, deflate=True)
    finally:
        output.close()
        for source in sources:
            source.close()
    result = {"source_files": len(manifest), "output_pages": len(plan), "operations": {"reordered": True, "rotation": sum(bool(int(item.get('rotation', 0)) % 360) for item in plan), "cropped": sum(isinstance(item.get('crop'), dict) for item in plan), "blank_pages": sum(bool(item.get('blank')) for item in plan)}}
    return target, "edited-document.pdf", "application/pdf", f"页面编辑完成，共 {len(plan)} 页", result


def _find_command(
    candidates: list[str],
    env_var: str | None = None,
    extra_paths: list[Path] | None = None,
) -> str | None:
    configured = os.environ.get(env_var, "").strip() if env_var else ""
    if configured:
        path = Path(configured).expanduser()
        if path.is_file():
            return str(path.resolve())
    for path in extra_paths or []:
        if path.is_file():
            return str(path.resolve())
    for candidate in candidates:
        found = shutil.which(candidate)
        if found:
            return found
    return None


def _find_libreoffice() -> str | None:
    extras = [
        Path("/Applications/LibreOffice.app/Contents/MacOS/soffice"),
        Path("/opt/homebrew/bin/soffice"),
        Path("/usr/local/bin/soffice"),
    ]
    for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)"):
        base = os.environ.get(variable)
        if base:
            extras.append(Path(base) / "LibreOffice" / "program" / "soffice.exe")
    return _find_command(
        ["soffice", "libreoffice", "soffice.exe"],
        "FANTASYCUBE_LIBREOFFICE_PATH",
        extras,
    )


def _find_ghostscript() -> str | None:
    extras = [Path("/opt/homebrew/bin/gs"), Path("/usr/local/bin/gs")]
    for variable in ("PROGRAMFILES", "PROGRAMFILES(X86)"):
        base = os.environ.get(variable)
        if not base:
            continue
        gs_root = Path(base) / "gs"
        if gs_root.exists():
            extras.extend(sorted(gs_root.glob("gs*/bin/gswin64c.exe"), reverse=True))
            extras.extend(sorted(gs_root.glob("gs*/bin/gswin32c.exe"), reverse=True))
    return _find_command(
        ["gs", "gswin64c", "gswin32c"],
        "FANTASYCUBE_GHOSTSCRIPT_PATH",
        extras,
    )


def _find_verapdf() -> str | None:
    return _find_command(
        ["verapdf", "verapdf.bat"],
        "FANTASYCUBE_VERAPDF_PATH",
    )


def _subprocess(command: list[str], timeout: int, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, cwd=str(cwd) if cwd else None, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout, check=False)


def office_convert_job(job: dict[str, Any], update: Progress) -> tuple[Path, str, str, str, dict[str, Any]]:
    office = _find_libreoffice()
    if not office:
        raise RuntimeError("未检测到 LibreOffice。请安装 LibreOffice 后重试高保真转换。")
    source = Path(job["input_path"])
    job_dir = source.parent
    output_dir = job_dir / "converted"
    profile = job_dir / "lo-profile"
    output_dir.mkdir(exist_ok=True)
    profile.mkdir(exist_ok=True)
    profile_uri = profile.resolve().as_uri()
    update(progress=18, message="正在启动 LibreOffice 隔离转换引擎")
    command = [
        office, "--headless", "--nologo", "--nodefault", "--nolockcheck", "--norestore", "--nofirststartwizard",
        f"-env:UserInstallation={profile_uri}", "--convert-to", "pdf", "--outdir", str(output_dir), str(source),
    ]
    completed = _subprocess(command, timeout=max(30, int(job["params"].get("timeout", 300))), cwd=job_dir)
    candidates = sorted(output_dir.glob("*.pdf"), key=lambda p: p.stat().st_mtime, reverse=True)
    if completed.returncode != 0 or not candidates:
        details = completed.stdout[-2000:] if completed.stdout else "LibreOffice 未生成 PDF"
        raise RuntimeError(f"LibreOffice 转换失败：{details}")
    generated = candidates[0]
    target = job_dir / "office-converted.pdf"
    shutil.move(str(generated), target)
    check = fitz.open(str(target))
    try:
        page_count = check.page_count
    finally:
        check.close()
    report = {"engine": "LibreOffice", "source_type": source.suffix.lower(), "pages": page_count, "console": (completed.stdout or "")[-1000:]}
    return target, f"{_safe_stem(job['original_name'])}.pdf", "application/pdf", f"LibreOffice 高保真转换完成，共 {page_count} 页", report


def _find_icc_profile(gs_path: str) -> Path | None:
    configured = os.environ.get("FANTASYCUBE_PDFA_ICC", "").strip()
    return _find_icc_profile_cached(str(Path(gs_path).resolve()), configured)


@lru_cache(maxsize=16)
def _find_icc_profile_cached(gs_path: str, configured: str) -> Path | None:
    if configured:
        path = Path(configured).expanduser()
        if path.is_file():
            return path.resolve()

    gs_binary = Path(gs_path)
    gs_root = gs_binary.parent.parent
    direct_candidates = [
        Path("/usr/share/color/icc/ghostscript/srgb.icc"),
        Path("/usr/share/color/icc/sRGB.icc"),
        Path("/usr/local/share/color/icc/sRGB.icc"),
        Path("/opt/homebrew/share/color/icc/sRGB.icc"),
        gs_root / "lib" / "default_rgb.icc",
        gs_root / "lib" / "srgb.icc",
        gs_root / "Resource" / "ColorSpace" / "default_rgb.icc",
    ]
    for candidate in direct_candidates:
        if candidate.is_file():
            return candidate.resolve()

    roots = [
        gs_root / "lib",
        gs_root / "Resource" / "ColorSpace",
        gs_root / "share" / "ghostscript",
        Path("/usr/share/color/icc"),
        Path("/usr/local/share/color/icc"),
        Path("/usr/share/ghostscript"),
        Path("/opt/homebrew/share/color/icc"),
        Path("/opt/homebrew/share/ghostscript"),
    ]
    names = ("srgb.icc", "sRGB.icc", "default_rgb.icc", "srgb_color_space_profile.icm")
    seen: set[Path] = set()
    for root in roots:
        try:
            root = root.resolve()
        except OSError:
            continue
        if root in seen or not root.exists():
            continue
        seen.add(root)
        for name in names:
            try:
                match = next(root.rglob(name), None)
            except OSError:
                match = None
            if match and match.is_file():
                return match
    return None


def _write_pdfa_def(path: Path, icc: Path) -> None:
    escaped = str(icc.resolve()).replace("\\", "/").replace("(", "\\(").replace(")", "\\)")
    path.write_text(f"""%!
/ICCProfile ({escaped}) def
[ /Title (FantasyCube PDF-A export)
  /DOCINFO pdfmark
[/_objdef {{icc_PDFA}} /type /stream /OBJ pdfmark
[{{icc_PDFA}} << /N 3 >> /PUT pdfmark
[{{icc_PDFA}} ICCProfile (r) file /PUT pdfmark
[/_objdef {{OutputIntent_PDFA}} /type /dict /OBJ pdfmark
[{{OutputIntent_PDFA}} << /Type /OutputIntent /S /GTS_PDFA1 /DestOutputProfile {{icc_PDFA}} /OutputConditionIdentifier (sRGB) >> /PUT pdfmark
[{{Catalog}} <</OutputIntents [ {{OutputIntent_PDFA}} ]>> /PUT pdfmark
""", encoding="latin-1")


def _parse_verapdf_json(text: str) -> tuple[bool | None, dict[str, Any]]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r'"compliant"\s*:\s*(true|false)', text, flags=re.I)
        return ((match.group(1).lower() == "true") if match else None), {"raw": text[-4000:]}
    compliant = None
    stack = [data]
    while stack:
        value = stack.pop()
        if isinstance(value, dict):
            for key, child in value.items():
                if str(key).lower() in {"compliant", "iscompliant"} and isinstance(child, bool):
                    compliant = child
                else:
                    stack.append(child)
        elif isinstance(value, list):
            stack.extend(value)
    return compliant, data


def pdfa_job(job: dict[str, Any], update: Progress) -> tuple[Path, str, str, str, dict[str, Any]]:
    gs = _find_ghostscript()
    if not gs:
        raise RuntimeError("未检测到 Ghostscript，无法执行 PDF/A 转换。")
    source = Path(job["input_path"])
    target = source.parent / "archive-pdfa.pdf"
    level = str(job["params"].get("level", "2b")).lower()
    part = {"1b": "1", "2b": "2", "3b": "3"}.get(level, "2")
    icc = _find_icc_profile(gs)
    if not icc:
        raise RuntimeError("未找到 sRGB ICC 配置文件。可通过 FANTASYCUBE_PDFA_ICC 指定 ICC 文件路径。")
    definition = source.parent / "PDFA_def.ps"
    _write_pdfa_def(definition, icc)
    update(progress=18, message=f"正在转换为 PDF/A-{level.upper()}")
    command = [
        gs, "-dBATCH", "-dNOPAUSE", "-dSAFER", f"--permit-file-read={icc.resolve()}",
        "-sDEVICE=pdfwrite", f"-dPDFA={part}",
        "-dPDFACompatibilityPolicy=1", "-sColorConversionStrategy=RGB", "-dEmbedAllFonts=true",
        "-dSubsetFonts=true", f"-sOutputFile={target}", str(definition), str(source),
    ]
    completed = _subprocess(command, timeout=max(60, int(job["params"].get("timeout", 600))), cwd=source.parent)
    if completed.returncode != 0 or not target.exists():
        raise RuntimeError(f"Ghostscript PDF/A 转换失败：{(completed.stdout or '')[-2000:]}")
    update(progress=80, message="正在验证 PDF/A 合规性")
    verifier = _find_verapdf()
    validation: dict[str, Any]
    compliant: bool | None
    if verifier:
        verified = _subprocess([verifier, "--format", "json", str(target)], timeout=300, cwd=source.parent)
        compliant, details = _parse_verapdf_json(verified.stdout or "")
        validation = {
            "engine": "veraPDF",
            "available": True,
            "executed": verified.returncode == 0,
            "return_code": verified.returncode,
            "compliant": compliant if verified.returncode == 0 else None,
            "details": details,
        }
        if verified.returncode != 0:
            compliant = None
    else:
        compliant = None
        doc = fitz.open(str(target))
        try:
            validation = {"engine": "basic structural check", "available": False, "compliant": None, "pages": doc.page_count, "message": "未安装 veraPDF，已完成结构检查但未进行标准合规认证。"}
        finally:
            doc.close()
    result = {"conversion_engine": "Ghostscript", "level": f"PDF/A-{level.upper()}", "icc_profile": icc.name, "validation": validation}
    if compliant is False:
        message = f"转换完成，但 veraPDF 判定 PDF/A-{level.upper()} 未通过"
    elif compliant is True:
        message = f"PDF/A-{level.upper()} 转换并通过 veraPDF 验证"
    elif verifier:
        message = f"PDF/A-{level.upper()} 转换完成，但 veraPDF 执行失败，结果尚未认证"
    else:
        message = f"PDF/A-{level.upper()} 转换完成，未安装 veraPDF，结果尚未认证"
    return target, f"pdfa_{_safe_stem(job['original_name'])}.pdf", "application/pdf", message, result


def capabilities() -> dict[str, Any]:
    gs = _find_ghostscript()
    icc = _find_icc_profile(gs) if gs else None
    payload = {
        "libreoffice": _find_libreoffice(),
        "ghostscript": gs,
        "pdfa_icc": str(icc) if icc else None,
        "verapdf": _find_verapdf(),
        "pikepdf": importlib.util.find_spec("pikepdf") is not None,
    }
    payload.update(compression_capabilities())
    return payload
