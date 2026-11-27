"""只读可填写 PDF 里已经存在的表单域。扫描件和普通正文不会被猜成题目。"""

from __future__ import annotations

import io
from pathlib import Path

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from formjson.errors import ConvertError
from formjson.table import MAX_BYTES

MAX_PAGES = 50
FIELD_TYPES = {"/Tx": "text", "/Btn": "button", "/Ch": "choice", "/Sig": "signature"}


def pdf_fields_to_json(data: bytes, *, max_bytes: int = MAX_BYTES, max_pages: int = MAX_PAGES) -> dict:
    if not data:
        raise ConvertError("empty", "The PDF is empty.")
    if len(data) > max_bytes:
        raise ConvertError("too_large", f"PDFs are limited to {max_bytes} bytes.")
    if not data.startswith(b"%PDF"):
        raise ConvertError("not_pdf", "This is not a PDF.")
    try:
        reader = PdfReader(io.BytesIO(data))
    except PdfReadError as exc:
        raise ConvertError("unreadable", "The PDF could not be read.") from exc
    if len(reader.pages) > max_pages:
        raise ConvertError("too_many_pages", f"This tool reads at most {max_pages} pages.")
    pages = _pages_for_names(reader)
    raw = reader.get_fields() or {}
    fields = []
    for name, field in raw.items():
        kind = FIELD_TYPES.get(str(field.get("/FT") or ""), "unknown")
        flags = _flags(field.get("/Ff"))
        value = _value(field.get("/V"))
        item = {
            "name": str(name),
            "type": kind,
            "value": value,
            "required": bool(flags & 2),
            "read_only": bool(flags & 1),
            "page": pages.get(str(name)),
        }
        if kind == "button":
            item["checked"] = value in {"Yes", "On"}
        fields.append(item)
    return {
        "kind": "acroform",
        "ocr": False,
        "field_count": len(fields),
        "fields": fields,
    }


def pack_pdfs(directory: Path, *, limit: int = 100) -> dict:
    if not directory.is_dir():
        raise ConvertError("not_directory", "Give a folder of PDFs, not a file.")
    paths = sorted(
        path for path in directory.iterdir()
        if path.is_file() and path.suffix.lower() == ".pdf"
    )
    if not paths:
        raise ConvertError("empty", "That folder has no PDF files.")
    if len(paths) > limit:
        raise ConvertError("too_many_files", f"This tool reads at most {limit} PDFs in one folder.")
    files = []
    for path in paths:
        try:
            payload = pdf_fields_to_json(path.read_bytes())
        except ConvertError as exc:
            files.append({"file": path.name, "ok": False, "error": exc.code, "message": str(exc)})
            continue
        files.append({"file": path.name, "ok": True, **payload})
    return {"file_count": len(files), "files": files}


def _pages_for_names(reader: PdfReader) -> dict[str, int]:
    found: dict[str, int] = {}
    for index, page in enumerate(reader.pages, start=1):
        for annot in page.get("/Annots") or []:
            obj = annot.get_object() if hasattr(annot, "get_object") else annot
            name = _name(obj)
            if name and name not in found:
                found[name] = index
    return found


def _name(obj) -> str:
    direct = obj.get("/T") if hasattr(obj, "get") else None
    if direct:
        return str(direct)
    parent = obj.get("/Parent") if hasattr(obj, "get") else None
    if parent is None:
        return ""
    parent_obj = parent.get_object() if hasattr(parent, "get_object") else parent
    return str(parent_obj.get("/T") or "")


def _flags(value) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _value(value):
    if value is None:
        return None
    if hasattr(value, "get_object"):
        value = value.get_object()
    text = str(value)
    if text.startswith("/") and " " not in text:
        return text[1:]
    return text
