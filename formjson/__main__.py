"""命令行入口。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from formjson.errors import ConvertError
from formjson.pdf_fields import pack_pdfs, pdf_fields_to_json
from formjson.server import serve
from formjson.table import table_to_json


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="formjson",
        description="把表格和可填写 PDF 收成 JSON。不识别扫描件，不调用模型。",
    )
    sub = parser.add_subparsers(dest="cmd")
    table = sub.add_parser("table", help="把一个表格文件打成 JSON")
    table.add_argument("path")
    pdf = sub.add_parser("pdf", help="把可填写 PDF 的表单域打成 JSON")
    pdf.add_argument("path")
    pack = sub.add_parser("pack", help="把一个文件夹里的 PDF 收成一份 JSON")
    pack.add_argument("path")
    server = sub.add_parser("serve", help="在本机开一个微接口")
    server.add_argument("--host", default="127.0.0.1")
    server.add_argument("--port", type=int, default=8714)
    args = parser.parse_args(argv)
    if not args.cmd:
        parser.print_help()
        return 0
    try:
        if args.cmd == "serve":
            serve(args.host, args.port)
            return 0
        file_path = Path(args.path)
        if args.cmd == "pack":
            payload = pack_pdfs(file_path)
        else:
            data = file_path.read_bytes()
            if args.cmd == "table":
                payload = table_to_json(data.decode("utf-8-sig"))
            else:
                payload = pdf_fields_to_json(data)
    except ConvertError as exc:
        print(f"formjson  {exc.code}  {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"formjson  {exc}", file=sys.stderr)
        return 1
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
