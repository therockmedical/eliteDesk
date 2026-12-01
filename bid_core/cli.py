"""CLI: `bid init-db`, `bid msc <công cụ> ...`, `bid msc-token-service`."""

from __future__ import annotations

import argparse
import json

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


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="bid", description="bid-assistant CLI")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    init = sub.add_parser("init-db", help="Tạo CSDL SQLite theo schema")
    init.add_argument("path", help="Ví dụ data/bid.sqlite3")
    _add_msc(sub)
    ts = sub.add_parser(
        "msc-token-service", help="Chạy msc_token_service chỉ trên 127.0.0.1, bắt khóa X-Bid-Key (hạng mục 0.4)"
    )
    ts.add_argument("--host", default="127.0.0.1")
    ts.add_argument("--port", type=int, default=8789)
    args = p.parse_args(argv)
    if args.cmd == "init-db":
        connect(args.path).close()
        print(f"Đã tạo {args.path}")
    elif args.cmd == "msc":
        return _run_msc(args)
    elif args.cmd == "msc-token-service":
        from bid_core.msc_token_guard import serve

        serve(args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
