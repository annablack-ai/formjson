"""把分隔符不统一的 UTF-8 表格收成一行一个对象。小数保持原样，避免金额被二进制浮点改掉。"""

from __future__ import annotations

import csv
import io
import re

from formjson.errors import ConvertError

MAX_BYTES = 2_000_000
DELIMITERS = (",", "\t", ";", "|")
DELIMITER_NAMES = {",": "comma", "\t": "tab", ";": "semicolon", "|": "pipe"}
_INT = re.compile(r"-?(0|[1-9]\d*)$")


def table_to_json(text: str, *, max_bytes: int = MAX_BYTES) -> dict:
    if text.startswith("\ufeff"):
        text = text[1:]
    raw = text.encode("utf-8")
    if len(raw) > max_bytes:
        raise ConvertError("too_large", f"Tables are limited to {max_bytes} bytes.")
    if "\x00" in text:
        raise ConvertError("not_table", "The upload is not a text table.")
    if not text.strip():
        raise ConvertError("empty", "The table is empty.")
    delimiter = _choose_delimiter(text)
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter, skipinitialspace=True))
    rows = [row for row in rows if any(cell.strip() for cell in row)]
    if len(rows) < 2:
        raise ConvertError("no_rows", "A table needs a header and at least one row.")
    seen: set[str] = set()
    columns = [_header(cell, index, seen) for index, cell in enumerate(rows[0])]
    records = []
    width = len(columns)
    for row in rows[1:]:
        if len(row) > width:
            for extra in range(width, len(row)):
                columns.append(_header("", extra, seen))
            width = len(columns)
        item = {}
        for index, column in enumerate(columns):
            cell = row[index] if index < len(row) else ""
            item[column] = _coerce(cell)
        records.append(item)
    return {
        "delimiter": DELIMITER_NAMES[delimiter],
        "columns": columns,
        "row_count": len(records),
        "rows": records,
    }


def _choose_delimiter(text: str) -> str:
    sample = [line for line in text.splitlines() if line.strip()][:20]
    best = ","
    best_score = -1
    for delimiter in DELIMITERS:
        counts = [_count_outside_quotes(line, delimiter) for line in sample]
        if max(counts) == 0:
            continue
        score = (100 if len(set(counts)) == 1 else 0) + sum(counts)
        if score > best_score:
            best = delimiter
            best_score = score
    return best


def _count_outside_quotes(line: str, delimiter: str) -> int:
    quoted = False
    count = 0
    for char in line:
        if char == '"':
            quoted = not quoted
        elif char == delimiter and not quoted:
            count += 1
    return count


def _header(raw: str, index: int, seen: set[str]) -> str:
    text = re.sub(r"\s+", " ", (raw or "").strip())
    if not text:
        text = f"column_{index + 1}"
    name = text
    suffix = 2
    while name in seen:
        name = f"{text}_{suffix}"
        suffix += 1
    seen.add(name)
    return name


def _coerce(value: str):
    text = value.strip()
    if text == "":
        return None
    lowered = text.lower()
    if lowered in {"true", "false"}:
        return lowered == "true"
    if _INT.match(text):
        return int(text)
    return text
