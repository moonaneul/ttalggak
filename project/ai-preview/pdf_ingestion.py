"""Extract authorized PDF text locally and retain page-level evidence provenance."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
from http.client import HTTPConnection, HTTPException
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from pdf_layout import ruled_rows, uncovered_image

ROOT = Path(__file__).resolve().parent
MAX_FILE_BYTES = 50 * 1024 * 1024
CHUNK_CHARS = 1800


def windows_ocr(image, language):
    if os.name != "nt":
        raise RuntimeError("Windows OCR is unavailable on this host")
    shell = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    command = [str(shell), "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "RemoteSigned",
               "-File", str(ROOT / "windows_ocr.ps1"),
               "-ImagePath", str(image), "-Language", language]
    result = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace",
                            timeout=30, creationflags=subprocess.CREATE_NO_WINDOW, check=False)
    if result.returncode != 0:
        raise RuntimeError(f"Windows OCR returned {result.returncode}")
    payload = json.loads(result.stdout)
    offset = 0
    lines = []
    for item in payload["lines"]:
        line = item["text"]
        lines.append({"start": offset, "end": offset + len(line), "bbox": item["bbox"]})
        offset += len(line) + 1
    return "\n".join(item["text"] for item in payload["lines"]), {
        "language": payload["language"], "image_width": payload["width"],
        "image_height": payload["height"], "coordinate_system": "rendered_page_pixels_top_left", "lines": lines,
    }


def read_pdf(path, source_id, *, pages=None, ocr="auto", language="ko", scan_profile="standard"):
    import pdfplumber
    from pypdf import PdfReader

    with path.open("rb") as stream:
        blob = stream.read(MAX_FILE_BYTES + 1)
    if len(blob) > MAX_FILE_BYTES:
        raise ValueError("PDF exceeds the 50 MiB local processing limit")
    if not blob.startswith(b"%PDF-"):
        raise ValueError("input must be a PDF")
    reader = PdfReader(BytesIO(blob), strict=False)
    if reader.is_encrypted:
        raise ValueError("encrypted PDFs require a locally approved readable copy")
    total_pages = len(reader.pages)
    selected = list(range(1, total_pages + 1) if pages is None else pages)
    if (not selected or any(type(page) is not int or not 1 <= page <= total_pages for page in selected)
            or len(set(selected)) != len(selected)):
        raise ValueError("invalid page selection")
    rows = []
    pdfium_doc = None
    with ExitStack() as resources:
        geometry = resources.enter_context(pdfplumber.open(BytesIO(blob), pages=selected))
        layout_pages = {page.page_number: page for page in geometry.pages}
        for page in selected:
            layout_page = layout_pages[page]
            native = reader.pages[page - 1].extract_text(extraction_mode="layout") or ""
            has_image = uncovered_image(layout_page)
            table = ruled_rows(layout_page) if native.strip() else None
            if table:
                native, table_layout = table
                row = page_row(source_id, page, native, "pdf_text", table_layout=table_layout)
            else:
                row = page_row(source_id, page, native, "pdf_text" if native.strip() else "unreadable")
            if ocr == "off":
                if has_image or not native.strip():
                    row["warning"] = "ocr_not_enabled"
            elif ocr == "always" or has_image or not native.strip():
                try:
                    if pdfium_doc is None:
                        from pypdfium2 import PdfDocument
                        pdfium_doc = PdfDocument(blob)
                        resources.callback(pdfium_doc.close)
                    text, layout = scan_page(pdfium_doc, page, language, scan_profile)
                    if text.strip():
                        row = page_row(source_id, page, text, "windows_ocr", ocr_layout=layout)
                    else:
                        row["warning"] = "no_text_recognized"
                except (ImportError, OSError, TimeoutError, subprocess.TimeoutExpired, RuntimeError, ValueError):
                    row["warning"] = "ocr_unavailable_or_failed"
            rows.append(row)
            layout_page.close()
    return {"source_id": source_id, "filename": path.name, "sha256": sha256(blob).hexdigest(),
            "total_pages": total_pages, "pages": rows}


def scan_page(pdfium_doc, number, language, scan_profile):
    page = pdfium_doc[number - 1]
    try:
        scale = min(3.0, 2300 / max(page.get_size()))
        bitmap = page.render(scale=scale)
        try:
            with TemporaryDirectory(prefix="ddalkkak-ocr-") as folder:
                image = Path(folder) / "page.png"
                with bitmap.to_pil() as rendered:
                    if scan_profile == "high-contrast":
                        from PIL import ImageFilter, ImageOps

                        with ImageOps.grayscale(rendered) as gray:
                            with ImageOps.autocontrast(gray, cutoff=1) as contrast:
                                with contrast.filter(ImageFilter.UnsharpMask(radius=2, percent=150)) as sharpened:
                                    sharpened.save(image)
                    else:
                        rendered.save(image)
                text, layout = windows_ocr(image, language)
                return text, {**layout, "scan_profile": scan_profile}
        finally:
            bitmap.close()
    finally:
        page.close()


def page_row(source_id, number, text, method, **details):
    return {"source_id": source_id, "page": number, "method": method, "text": text,
            "transcript_requires_review": method == "windows_ocr", **details}


def text_chunks(text):
    start = 0
    while start < len(text):
        end = min(len(text), start + CHUNK_CHARS)
        if end < len(text):
            boundary = text.rfind("\n", start, end)
            if boundary > start:
                end = boundary + 1
        line_end = start
        count = 0
        for line in text[start:end].splitlines(keepends=True):
            count += bool(line.strip())
            if count > 30:
                end = line_end
                break
            line_end += len(line)
        if text[start:end].strip():
            yield start, text[start:end]
        start = end


def payload_batches(extraction, project_id):
    docs = []
    for page in extraction["pages"]:
        for index, (offset, text) in enumerate(text_chunks(page["text"]), 1):
            docs.append({
                "id": f'{page["source_id"]}:p{page["page"]}:{index}', "source_id": page["source_id"],
                "project_id": project_id, "page": page["page"], "page_offset": offset,
                "text_method": page["method"], "text": text, "ai_allowed": True,
            })
    batch = []
    characters = 0
    lines = 0
    for doc in docs:
        item_chars = len(doc["text"])
        item_lines = sum(bool(line.strip()) for line in doc["text"].splitlines())
        if batch and (len(batch) == 8 or characters + item_chars > 4000 or lines + item_lines > 35):
            yield {"project_id": project_id, "documents": batch}
            batch, characters, lines = [], 0, 0
        batch.append(doc)
        characters += item_chars
        lines += item_lines
    if batch:
        yield {"project_id": project_id, "documents": batch}


def add_locations(fields, pages):
    indexed = {(page["source_id"], page["page"]): page for page in pages}
    for candidates in fields.values():
        for candidate in candidates:
            page = indexed.get((candidate.get("source_id"), candidate["page"]))
            if not page or "page_start" not in candidate:
                continue
            start, end = candidate["page_start"], candidate["page_end"]
            if candidate["quote"] != page["text"][start:end]:
                continue
            for key, locations in (("table_layout", "rows"), ("ocr_layout", "lines")):
                layout = page.get(key)
                if not layout:
                    continue
                matches = [item for item in layout[locations] if item["start"] < end and start < item["end"]]
                if matches:
                    candidate["source_location"] = {"coordinate_system": layout["coordinate_system"],
                                                    "locations": matches}


def analyze_locally(batches, port, token, *, pages=()):
    from document_assistant import FIELDS, documents_disagree

    if not 1 <= port <= 65535 or len(token) < 24:
        raise ValueError("invalid local preview settings")
    results = []
    for payload in batches:
        proposal = {"action": "document_draft", "payload": payload}
        connection = HTTPConnection("127.0.0.1", port, timeout=90)
        try:
            connection.request("POST", "/preview/v1/drafts", body=json.dumps(proposal, ensure_ascii=False).encode("utf-8"),
                               headers={"Content-Type": "application/json; charset=utf-8", "X-Internal-Token": token})
            with connection.getresponse() as response:
                if response.status == 200:
                    result = json.load(response)
                    if not isinstance(result, dict) or "model_status" not in result:
                        raise ValueError("invalid local AI response")
                    results.append(result)
                else:
                    results.append({"model_status": "preview_rejected", "http_status": response.status})
        except (OSError, HTTPException, ValueError):
            results.append({"model_status": "preview_unavailable"})
        finally:
            connection.close()
    fields = {field: [item for result in results for item in result.get("fields", {}).get(field, [])]
              for field in FIELDS}
    add_locations(fields, pages)
    aggregate_status = ("no_readable_pages" if not results else
                        "complete" if all(result["model_status"] == "completed" for result in results) else "partial")
    return {
        "status": aggregate_status,
        "fields": fields,
        "missing_fields": [field for field in FIELDS if not fields[field]],
        "differences_to_review": [field for field in FIELDS if documents_disagree(field, fields[field])],
        "page_warnings": [{"source_id": page["source_id"], "page": page["page"], "warning": page["warning"]}
                          for page in pages if "warning" in page],
        "batches": results,
    }


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("pdf", type=Path)
    cli.add_argument("--source-id", required=True)
    cli.add_argument("--compare-pdf", type=Path)
    cli.add_argument("--compare-source-id")
    cli.add_argument("--project-id")
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--page", type=int, action="append")
    cli.add_argument("--ocr", choices=("auto", "always", "off"), default="auto")
    cli.add_argument("--scan-profile", choices=("standard", "high-contrast"), default="standard")
    cli.add_argument("--language", default="ko")
    cli.add_argument("--local-ai-port", type=int)
    cli.add_argument("--ai-allowed", action="store_true",
                     help="Export the AI payload only when this document is authorized for local AI")
    args = cli.parse_args()
    if (not args.source_id.strip() or len(args.source_id) > 96
            or (bool(args.compare_pdf) != bool(args.compare_source_id))
            or (args.compare_source_id and (not args.compare_source_id.strip()
                or args.compare_source_id == args.source_id or len(args.compare_source_id) > 96))
            or (args.ai_allowed and not args.project_id)
            or (args.project_id and len(args.project_id) > 120)
            or (args.local_ai_port is not None and not args.ai_allowed)):
        cli.error("provide a valid source ID and explicitly authorize the project for AI input")
    options = {"ocr": args.ocr, "language": args.language, "scan_profile": args.scan_profile}
    result = read_pdf(args.pdf, args.source_id, pages=args.page, **options)
    page_group = result["pages"]
    if args.compare_pdf:
        result["comparison"] = read_pdf(args.compare_pdf, args.compare_source_id, **options)
        page_group = [*page_group, *result["comparison"]["pages"]]
    if args.ai_allowed:
        batches = list(payload_batches({"pages": page_group}, args.project_id))
        result["ai_batches"] = batches
        if args.local_ai_port is not None:
            result["analysis"] = analyze_locally(
                batches, args.local_ai_port, os.environ.get("SSAFY_LOOPBACK_TOKEN", ""), pages=page_group,
            )
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(result, output, ensure_ascii=False, indent=2)
    print(f'{len(result["pages"])} page(s) saved')


if __name__ == "__main__":
    main()
