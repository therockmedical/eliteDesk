"""CLI: `bid init-db`, `bid parse`, `bid parse-file`, `bid msc ...`, `bid msc-token-service`, `bid law`, `bid law-index`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from bid_core import __version__
from bid_core import msc as core_msc
from bid_core.db import connect


def _add_msc(sub) -> None:
    m = sub.add_parser("msc", help="Tra cứu muasamcong qua vendor/msc (in JSON)")
    ms = m.add_subparsers(dest="tool", required=True)
    ms.add_parser("status", help="Kiểm phiên đăng nhập")
    t = ms.add_parser("tbmt", help="TBMT theo mã IB hoặc đơn vị")
    t.add_argument("--code")
    t.add_argument("--unit")
    t.add_argument("-n", type=int, default=5)
    t.add_argument("--detail", action="store_true", help="Kèm biên bản mở thầu, kết quả")
    k = ms.add_parser("khlcnt", help="KHLCNT theo mã PL hoặc đơn vị")
    k.add_argument("--code")
    k.add_argument("--unit")
    k.add_argument("-n", type=int, default=5)
    k.add_argument("--date-from")
    k.add_argument("--date-to")
    k.add_argument("--detail", action="store_true")
    p = ms.add_parser("price", help="Tra giá trúng thầu")
    p.add_argument("keyword")
    p.add_argument("--tab", default="thiet_bi_vat_tu_y_te", choices=core_msc.PRICE_TABS)
    p.add_argument("--keyword-not")
    p.add_argument("--page-size", type=int, default=20)
    p.add_argument("--page", type=int, default=0)
    w = ms.add_parser("watchlist", help="Danh sách đơn vị theo dõi")
    w.add_argument("action", choices=core_msc.WATCHLIST_ACTIONS, nargs="?", default="list")
    w.add_argument("--id", dest="unit_id")
    w.add_argument("--name")
    e = ms.add_parser("export", help="Xuất báo cáo mã IB/PL")
    e.add_argument("code")
    e.add_argument("--out-root")


def _run_msc(a) -> int:
    if a.tool == "status":
        r = core_msc.msc_status()
    elif a.tool == "tbmt":
        r = core_msc.msc_tbmt(a.code, a.unit, a.n, a.detail)
    elif a.tool == "khlcnt":
        r = core_msc.msc_khlcnt(a.code, a.unit, a.n, a.date_from, a.date_to, a.detail)
    elif a.tool == "price":
        r = core_msc.msc_price(a.keyword, a.tab, a.keyword_not, a.page_size, a.page)
    elif a.tool == "watchlist":
        r = core_msc.msc_watchlist(a.action, a.unit_id, a.name)
    else:
        r = core_msc.msc_export(a.code, a.out_root)
    print(json.dumps(r.to_dict(), ensure_ascii=False, indent=2))
    return 0 if r.ok else 1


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
    law = sub.add_parser("law", help="Tra luật: nguyên văn Điều/khoản + trạng thái hiệu lực")
    law.add_argument("van_ban", help="Ví dụ 'NĐ 214/2025' hoặc nd-214-2025")
    law.add_argument("dieu")
    law.add_argument("khoan", nargs="?")
    law.add_argument("--diem")
    law.add_argument("--ngay", help="Mốc gói thầu YYYY-MM-DD (cảnh báo chuyển tiếp)")
    idx = sub.add_parser("law-index", help="Xuất chỉ mục {văn bản, Điều, khoản, điểm} -> vị trí (JSON)")
    idx.add_argument("--out", help="File JSON; bỏ trống thì in ra màn hình")
    _add_msc(sub)
    hi = sub.add_parser("hsmt-import", help="Nhận E-HSMT vừa tải vào HSMT/<IB>/ (kiểm mã IB, sha256, manifest)")
    hi.add_argument("code", help="Mã IB")
    hi.add_argument("--src", help="Thư mục tải về hoặc file PDF (mặc định ~/Downloads)")
    hi.add_argument("--url", default="", help="URL trang chi tiết TBMT")
    hi.add_argument("--max-age-h", type=float, default=24)
    ts = sub.add_parser(
        "msc-token-service", help="Chạy msc_token_service chỉ trên 127.0.0.1, bắt khóa X-Bid-Key (hạng mục 0.4)"
    )
    ts.add_argument("--host", default="127.0.0.1")
    ts.add_argument("--port", type=int, default=8789)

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
    if args.cmd == "law":
        from bid_core.law.tra_cuu import get_article

        print(json.dumps(get_article(args.van_ban, args.dieu, args.khoan, args.diem, ngay=args.ngay),
                         ensure_ascii=False, indent=1))
    elif args.cmd == "law-index":
        from bid_core.law.corpus import build_index

        out = json.dumps(build_index(), ensure_ascii=False, indent=0)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as f:
                f.write(out)
            print(f"Đã ghi {args.out}")
        else:
            print(out)
    if args.cmd == "init-db":
        connect(args.path).close()
        print(f"Đã tạo {args.path}")
        return 0
    if args.cmd == "parse":
        return _cmd_parse(args)
    if args.cmd == "parse-file":
        return _cmd_parse_file(args)
    if args.cmd == "hsmt-import":
        from bid_core.hsmt_import import hsmt_import

        r = hsmt_import(args.code, args.src, args.url, args.max_age_h)
        print(json.dumps(r.to_dict(), ensure_ascii=False, indent=2))
        return 0 if r.ok else 1
    if args.cmd == "msc":
        return _run_msc(args)
    if args.cmd == "msc-token-service":
        from bid_core.msc_token_guard import serve

        serve(args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
