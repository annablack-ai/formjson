"""本机微接口。默认只听 127.0.0.1，不主动暴露到公网。"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

from formjson import __version__
from formjson.errors import ConvertError
from formjson.pdf_fields import MAX_PAGES, pdf_fields_to_json
from formjson.table import MAX_BYTES, table_to_json

SPEC = {
    "name": "formjson",
    "version": __version__,
    "local": True,
    "price_usd": 0,
    "does": [
        "Turn a UTF-8 table (comma, tab, semicolon, or pipe) into JSON rows",
        "Turn fillable PDF fields into JSON",
    ],
    "does_not": [
        "OCR a scanned page",
        "Invent questions from ordinary paragraph text",
        "Call a language model",
    ],
    "endpoints": {
        "GET /health": "liveness",
        "GET /v1": "this description",
        "POST /v1/table": "raw UTF-8 table",
        "POST /v1/pdf-fields": "raw PDF bytes",
    },
    "limits": {"max_bytes": MAX_BYTES, "max_pages": MAX_PAGES},
}


class FormHandler(BaseHTTPRequestHandler):
    limit = MAX_BYTES
    server_version = "formjson/0.1"

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/health":
            self._json(200, {"ok": True, "name": "formjson"})
            return
        if path in {"/", "/v1"}:
            self._json(200, SPEC)
            return
        self._json(404, {"error": "not_found", "message": "Use /v1, /v1/table, or /v1/pdf-fields."})

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            body = self._body()
            if path == "/v1/table":
                payload = table_to_json(body.decode("utf-8-sig"), max_bytes=self.limit)
            elif path == "/v1/pdf-fields":
                payload = pdf_fields_to_json(body, max_bytes=self.limit)
            else:
                self._json(404, {"error": "not_found", "message": "Use /v1/table or /v1/pdf-fields."})
                return
        except UnicodeDecodeError:
            self._json(400, {"error": "encoding", "message": "Tables must be UTF-8."})
            return
        except ConvertError as exc:
            status = 413 if exc.code in {"too_large", "too_many_pages"} else 400
            self._json(status, {"error": exc.code, "message": str(exc)})
            return
        self._json(200, payload)

    def log_message(self, fmt, *args):
        return

    def _body(self) -> bytes:
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            raise ConvertError("length_required", "Send a Content-Length.")
        try:
            length = int(raw_length)
        except ValueError as exc:
            raise ConvertError("length_required", "Content-Length must be a number.") from exc
        if length < 0:
            raise ConvertError("length_required", "Content-Length must be a number.")
        if length > self.limit:
            raise ConvertError("too_large", f"Uploads are limited to {self.limit} bytes.")
        return self.rfile.read(length)

    def _json(self, status: int, payload: dict) -> None:
        body = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def serve(host: str = "127.0.0.1", port: int = 8714) -> None:
    server = ThreadingHTTPServer((host, port), FormHandler)
    print(f"formjson  http://{host}:{port}/v1", flush=True)
    print("只听本机。表格 POST /v1/table ，可填写 PDF POST /v1/pdf-fields 。", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nformjson 停了。")
    finally:
        server.server_close()
