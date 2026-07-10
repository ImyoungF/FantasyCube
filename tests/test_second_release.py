from __future__ import annotations

import io
import json
import os
import stat
import sys
import time
import zipfile
from pathlib import Path

import fitz
import job_operations
from job_worker import public_job_error
import pytest


def wait_for_terminal(client, job_id: str, timeout: float = 45):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        response = client.get(f"/api/v1/jobs/{job_id}")
        assert response.status_code == 200
        last = response.get_json()
        if last["status"] in {"completed", "failed", "cancelled", "expired"}:
            return last
        time.sleep(0.2)
    pytest.fail(f"job did not finish: {last}")


def cleanup(client, *job_ids):
    for job_id in job_ids:
        client.delete(f"/api/v1/jobs/{job_id}")


def submit_multi(client, operation: str, files: list[tuple[bytes, str]], **params):
    data = {key: json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value).lower() if isinstance(value, bool) else str(value) for key, value in params.items()}
    data["fileInput"] = [(io.BytesIO(payload), name) for payload, name in files]
    response = client.post(f"/api/v1/jobs/{operation}", data=data, content_type="multipart/form-data")
    assert response.status_code == 202, response.get_data(as_text=True)
    return response.get_json()


def make_minimal_docx() -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        )
        archive.writestr(
            "word/document.xml",
            '<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>fixture</w:t></w:r></w:p></w:body></w:document>',
        )
    return buffer.getvalue()


def make_private_pdf(source: bytes) -> bytes:
    doc = fitz.open(stream=source, filetype="pdf")
    doc.set_metadata({"title": "Secret title", "author": "Alice", "keywords": "internal"})
    annot = doc[0].add_text_annot((90, 90), "private note")
    annot.update()
    output = io.BytesIO()
    doc.save(output)
    doc.close()
    return output.getvalue()


def write_executable(path: Path, content: str) -> None:
    script_path = path.with_suffix(".py")
    script_path.write_text(content, encoding="utf-8")
    if sys.platform == "win32":
        bat = path.with_name(path.name + ".bat")
        bat.write_text(f'@"{sys.executable}" "%~dp0{script_path.name}" %*', encoding="ascii")
    else:
        path.write_text(f"#!{sys.executable}\n{content}", encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def test_health_is_public_1_0_0(client):
    payload = client.get("/api/v1/health").get_json()
    assert payload["version"] == "1.0.0"
    assert isinstance(payload.get("tools"), int) and payload["tools"] > 0


def test_privacy_inspection_and_cleanup(client, text_pdf_bytes):
    private_pdf = make_private_pdf(text_pdf_bytes)
    inspect = client.post(
        "/api/v1/privacy/inspect",
        data={"fileInput": (io.BytesIO(private_pdf), "private.pdf")},
        content_type="multipart/form-data",
    )
    assert inspect.status_code == 200, inspect.get_data(as_text=True)
    report = inspect.get_json()
    assert report["metadata_fields"] >= 2
    assert report["annotations"] >= 1
    job = submit_multi(client, "privacy-clean", [(private_pdf, "private.pdf")], metadata=True, annotations=True)
    try:
        finished = wait_for_terminal(client, job["id"])
        assert finished["status"] == "completed", finished
        assert finished["result"]["removed"] >= 1
        download = client.get(f"/api/v1/jobs/{job['id']}/download")
        assert download.status_code == 200
        cleaned = fitz.open(stream=download.data, filetype="pdf")
        try:
            assert not cleaned.metadata.get("title")
            assert not cleaned.metadata.get("author")
            assert sum(1 for _ in (cleaned[0].annots() or [])) == 0
        finally:
            cleaned.close()
    finally:
        cleanup(client, job["id"])



def test_privacy_cleanup_preserves_links_when_not_selected(tmp_path, text_pdf_bytes):
    from job_operations import privacy_clean

    source = tmp_path / "linked.pdf"
    target = tmp_path / "cleaned.pdf"
    doc = fitz.open(stream=text_pdf_bytes, filetype="pdf")
    annot = doc[0].add_text_annot((90, 90), "remove this note")
    annot.update()
    doc[0].insert_link({
        "kind": fitz.LINK_URI,
        "from": fitz.Rect(70, 100, 220, 130),
        "uri": "https://example.invalid",
    })
    doc.save(source)
    doc.close()

    privacy_clean(source, target, {
        "metadata": False,
        "annotations": True,
        "links": False,
        "forms": False,
        "attachments": False,
        "javascript": False,
        "layers": False,
    })
    cleaned = fitz.open(target)
    try:
        assert sum(1 for _ in (cleaned[0].annots() or [])) == 0
        assert len(cleaned[0].get_links()) == 1
    finally:
        cleaned.close()

def test_page_editor_plan_reorders_rotates_crops_and_inserts_blank(client, text_pdf_bytes):
    plan = [
        {"source": 0, "page": 1, "rotation": 90, "crop": {"x": 0.1, "y": 0.1, "w": 0.8, "h": 0.8}},
        {"blank": {"width": 420, "height": 595}, "rotation": 0},
        {"source": 0, "page": 0, "rotation": 0, "crop": {"x": 0.1, "y": 0.1, "w": 0.8, "h": 0.8}},
    ]
    job = submit_multi(client, "page-edit", [(text_pdf_bytes, "pages.pdf")], plan=plan)
    try:
        finished = wait_for_terminal(client, job["id"])
        assert finished["status"] == "completed", finished
        assert finished["result"]["output_pages"] == 3
        download = client.get(f"/api/v1/jobs/{job['id']}/download")
        doc = fitz.open(stream=download.data, filetype="pdf")
        try:
            assert doc.page_count == 3
            assert doc[0].rotation == 90
            assert doc[0].rect.width < 792
            assert round(doc[1].rect.width) == 420
            assert doc[2].rect.width < 612
        finally:
            doc.close()
    finally:
        cleanup(client, job["id"])


def test_batch_workflow_outputs_zip_and_report(client, text_pdf_bytes):
    steps = [
        {"type": "rotate", "params": {"angle": 90, "pages": "1"}},
        {"type": "page_numbers", "params": {"start": 5, "position": "bottom", "fontSize": 10}},
        {"type": "watermark", "params": {"text": "Internal", "fontSize": 28, "opacity": 0.18}},
        {"type": "compress", "params": {}},
    ]
    job = submit_multi(client, "workflow", [(text_pdf_bytes, "alpha.pdf"), (text_pdf_bytes, "beta.pdf")], steps=steps)
    try:
        finished = wait_for_terminal(client, job["id"])
        assert finished["status"] == "completed", finished
        assert finished["output_mime"] == "application/zip"
        download = client.get(f"/api/v1/jobs/{job['id']}/download")
        assert download.status_code == 200
        archive = zipfile.ZipFile(io.BytesIO(download.data))
        names = archive.namelist()
        assert "workflow-report.json" in names
        pdf_names = [name for name in names if name.endswith(".pdf")]
        assert len(pdf_names) == 2
        report = json.loads(archive.read("workflow-report.json"))
        assert len(report["files"]) == 2
        assert len(report["steps"]) == 4
    finally:
        cleanup(client, job["id"])


def test_office_conversion_uses_isolated_libreoffice_command(monkeypatch, tmp_path):
    """Verify LibreOffice is invoked with isolated profile, argument list,
    and that internal paths do not leak on failure.  Only mock the external
    process boundary — the real office_convert_job function is exercised."""
    from unittest.mock import Mock
    from reportlab.pdfgen import canvas as reportlab_canvas

    # -- Arrange -----------------------------------------------------------
    completed = Mock(returncode=0, stdout="conversion ok\n", stderr="")
    run_mock = Mock(return_value=completed)
    monkeypatch.setattr("job_operations.subprocess.run", run_mock)

    fake_office = r"C:\Fake\soffice.exe" if os.name == "nt" else "/fake/soffice"
    monkeypatch.setattr("job_operations._find_libreoffice", lambda fake=fake_office: fake)



    # Provide a minimal job directory and input file
    job_dir = tmp_path / "job-abc"
    job_dir.mkdir()
    source = job_dir / "report.docx"
    source.write_bytes(make_minimal_docx())

    # Pre-create the output PDF that the real function expects to find
    # after the mocked subprocess "succeeds"
    output_dir = job_dir / "converted"
    output_dir.mkdir()
    fake_pdf = output_dir / "report.pdf"
    c = reportlab_canvas.Canvas(str(fake_pdf))
    c.drawString(72, 760, "Mock LibreOffice output")
    c.save()

    job = {
        "id": "abc123",
        "operation": "office-convert",
        "input_path": str(source),
        "original_name": "report.docx",
        "params": {"timeout": 60},
    }

    update_calls: list[dict] = []
    def update(**fields):
        update_calls.append(fields)

    # -- Act ---------------------------------------------------------------
    output_path, filename, mime, message, report = job_operations.office_convert_job(job, update)

    # -- Assert ------------------------------------------------------------
    # 1. engine reported correctly
    assert report["engine"] == "LibreOffice"

    # 2. subprocess.run was called exactly once
    run_mock.assert_called_once()
    command = run_mock.call_args.args[0]
    assert isinstance(command, list), "command must be a list, not a string"

    # 3. shell=False (default)
    assert run_mock.call_args.kwargs.get("shell", False) is False

    # 4. executable is the faked soffice
    assert command[0] in {r"C:\Fake\soffice.exe", "/fake/soffice"}

    # 5. required flags
    assert "--headless" in command

    # 6. isolated LibreOffice profile per conversion
    profile_args = [a for a in command if a.startswith("-env:UserInstallation=file:")]
    assert len(profile_args) == 1, "must have exactly one isolated profile argument"

    # 7. --convert-to pdf
    assert "--convert-to" in command
    pdf_index = command.index("--convert-to")
    assert command[pdf_index + 1] == "pdf"

    # 8. --outdir present
    assert "--outdir" in command

    # 9. source file is the last argument
    assert command[-1] == str(source)

    # 10. output returned
    assert output_path.suffix == ".pdf"
    assert filename.endswith(".pdf")
    assert mime == "application/pdf"

    # 11. profile directory created
    profile_dir = job_dir / "lo-profile"
    assert profile_dir.is_dir(), "isolated profile directory was not created"

    # 12. error sanitisation: internal paths must not reach the client.
    # office_convert_job may include raw paths in its RuntimeError; the
    # worker wraps it via public_job_error before sending it to the API.
    job_dir2 = tmp_path / "job-def"
    job_dir2.mkdir()
    source2 = job_dir2 / "bad.docx"
    source2.write_bytes(make_minimal_docx())
    output_dir2 = job_dir2 / "converted"
    output_dir2.mkdir()

    job2 = {
        "id": "def456",
        "operation": "office-convert",
        "input_path": str(source2),
        "original_name": "bad.docx",
        "params": {"timeout": 60},
    }

    error_completed = Mock(returncode=1, stdout="/home/user/private/bad.docx: error\n")
    monkeypatch.setattr("job_operations.subprocess.run", Mock(return_value=error_completed))

    try:
        job_operations.office_convert_job(job2, update)
    except RuntimeError as exc:
        code, message = public_job_error(exc)
        assert code == "ENGINE_FAILED"
        assert "/home/user" not in message, f"internal path leaked to client: {message}"
        assert "bad.docx" not in message, f"filename leaked to client: {message}"
    else:
        pytest.fail("expected RuntimeError for failed conversion")


def test_pdfa_conversion_and_verification_protocol(client, text_pdf_bytes, tmp_path, monkeypatch):
    tool_dir = tmp_path / "bin"
    tool_dir.mkdir()
    icc = tmp_path / "sRGB.icc"
    icc.write_bytes(b"fake-icc-for-command-test")
    write_executable(tool_dir / "gs", """#!/usr/bin/env python3
import pathlib, shutil, sys
out = next(arg.split('=', 1)[1] for arg in sys.argv if arg.startswith('-sOutputFile='))
source = pathlib.Path(sys.argv[-1])
shutil.copy2(source, out)
""")
    write_executable(tool_dir / "verapdf", """#!/usr/bin/env python3
print('{"report":{"jobs":[{"validationResult":{"compliant":true}}]}}')
""")
    monkeypatch.setenv("PATH", f"{tool_dir}{os.pathsep}{os.environ.get('PATH', '')}")
    monkeypatch.setenv("FANTASYCUBE_PDFA_ICC", str(icc))
    job = submit_multi(client, "pdfa", [(text_pdf_bytes, "archive.pdf")], level="2b", timeout=60)
    try:
        finished = wait_for_terminal(client, job["id"])
        assert finished["status"] == "completed", finished
        assert finished["result"]["validation"]["compliant"] is True
        assert finished["result"]["level"] == "PDF/A-2B"
    finally:
        cleanup(client, job["id"])


def test_office_rejects_unsupported_extension(client):
    response = client.post(
        "/api/v1/jobs/office-convert",
        data={"fileInput": (io.BytesIO(b"x"), "script.exe")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 400


def test_real_libreoffice_conversion_when_available(client):
    from docx import Document
    from job_operations import capabilities

    if not capabilities().get("libreoffice"):
        pytest.skip("LibreOffice is not installed")
    buffer = io.BytesIO()
    document = Document()
    document.add_heading("FantasyCube 1.0.0", level=0)
    document.add_paragraph("Real LibreOffice integration fixture")
    document.save(buffer)
    job = submit_multi(client, "office-convert", [(buffer.getvalue(), "real-engine.docx")], timeout=120)
    try:
        finished = wait_for_terminal(client, job["id"], timeout=120)
        assert finished["status"] == "completed", finished
        assert finished["result"]["engine"] == "LibreOffice"
        output = client.get(f"/api/v1/jobs/{job['id']}/download")
        doc = fitz.open(stream=output.data, filetype="pdf")
        try:
            assert doc.page_count >= 1
        finally:
            doc.close()
    finally:
        cleanup(client, job["id"])


def test_real_ghostscript_pdfa_when_available(client, text_pdf_bytes):
    from job_operations import capabilities

    engines = capabilities()
    if not engines.get("ghostscript") or not engines.get("pdfa_icc"):
        pytest.skip("Ghostscript or ICC profile is not installed")
    job = submit_multi(client, "pdfa", [(text_pdf_bytes, "real-pdfa.pdf")], level="2b", timeout=120)
    try:
        finished = wait_for_terminal(client, job["id"], timeout=120)
        assert finished["status"] == "completed", finished
        assert finished["result"]["conversion_engine"] == "Ghostscript"
        assert finished["result"]["level"] == "PDF/A-2B"
        output = client.get(f"/api/v1/jobs/{job['id']}/download")
        doc = fitz.open(stream=output.data, filetype="pdf")
        try:
            assert doc.page_count == 2
        finally:
            doc.close()
    finally:
        cleanup(client, job["id"])






