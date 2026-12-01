"""CLI: `bid init-db`, `bid parse` (bộ E-HSMT), `bid parse-file` (một file)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from bid_core import __version__
from bid_core.db import connect


def _cmd_parse(args) -> int:
    from bid_core.parser import format_report, parse_package, write_outputs
    from bid_core.parser.egp import detect_sections, extract_lots, parse_cover_metadata
    from bid_core.parser.package import find_webform_pdf
    from bid_core.parser.pdf_reader import read_pdf_pages

    targets = [Path(args.target)]
    if args.all:
        targets = [d for d in sorted(Path(args.target).iterdir()) if d.is_dir() and list(d.glob("*.pdf"))]
    lots = [x.strip() for x in args.lots.split(",") if x.strip()] if args.lots else []
    rc = 0
    for t in targets:
        if not t.is_dir():
            print(f"Không thấy thư mục: {t}", file=sys.stderr)
            rc = 1
            continue
        if args.list_lots:
            pdf = find_webform_pdf(t)
            if not pdf:
                print(f"{t.name}: không có PDF")
                continue
            pages = read_pdf_pages(pdf)
            meta = parse_cover_metadata(pages[0])
            secs = detect_sections(pages)
            found = extract_lots(pages, secs["chuong_2_ebdl"]) if "chuong_2_ebdl" in secs else []
            print(f"{t.name} | {meta.get('etbmt')} | {len(pages)} trang | {len(found)} phần/lô")
            for i, lt in enumerate(found, 1):
                print(f"  {i:3d}. {lt['code']} | BĐDT {lt['bid_security_vnd']:>12s} | {lt['name'][:85]}")
            continue
        out = Path(args.out) if args.out and not args.all else t / "_parsed"
        pkg = parse_package(t, out, lots)
        write_outputs(pkg, out)
        print(format_report(pkg))
        print(f"Đã ghi kết quả vào {out}")
    return rc


def _cmd_parse_file(args) -> int:
    from bid_core.parser import OK, parse_document

    d = parse_document(Path(args.file), args.ma)
    if args.json:
        for b in d.blocks:
            print(json.dumps(b.to_dict(), ensure_ascii=False))
    else:
        print(json.dumps(d.summary(), ensure_ascii=False, indent=2))
    return 0 if d.trang_thai == OK else 2


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows console mặc định cp1252
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(prog="bid", description="bid-assistant CLI")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    init = sub.add_parser("init-db", help="Tạo CSDL SQLite theo schema")
    init.add_argument("path", help="Ví dụ data/bid.sqlite3")

    ps = sub.add_parser("parse", help="Đọc một bộ E-HSMT (PDF webform + File_IB*.zip)")
    ps.add_argument("target", help="Thư mục gói, ví dụ HSMT/IB2600622367 (hoặc thư mục cha khi dùng --all)")
    ps.add_argument("--out", help="Thư mục kết quả (mặc định <gói>/_parsed)")
    ps.add_argument("--lots", default="", help="Lọc mã phần/lô, phân cách bằng dấu phẩy")
    ps.add_argument("--list-lots", action="store_true", help="Chỉ liệt kê phần/lô")
    ps.add_argument("--all", action="store_true", help="Chạy mọi thư mục con có PDF")

    pf = sub.add_parser("parse-file", help="Đọc một file DOCX/PDF/XLSX thành khối")
    pf.add_argument("file")
    pf.add_argument("--ma", default="F1", help="Tiền tố block_id (mặc định F1)")
    pf.add_argument("--json", action="store_true", help="In từng khối dạng JSON lines")

    args = p.parse_args(argv)
    if args.cmd == "init-db":
        connect(args.path).close()
        print(f"Đã tạo {args.path}")
        return 0
    if args.cmd == "parse":
        return _cmd_parse(args)
    if args.cmd == "parse-file":
        return _cmd_parse_file(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
