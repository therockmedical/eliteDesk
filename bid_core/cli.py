"""CLI: `bid init-db <đường dẫn>`, `bid law <văn bản> <Điều> [khoản]`, `bid law-index`."""

from __future__ import annotations

import argparse
import json

from bid_core import __version__
from bid_core.db import connect


def main(argv: list[str] | None = None) -> int:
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


if __name__ == "__main__":
    raise SystemExit(main())
