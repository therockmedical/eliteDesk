"""CLI tối thiểu: `bid init-db <đường dẫn>`."""

from __future__ import annotations

import argparse

from bid_core import __version__
from bid_core.db import connect


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="bid", description="bid-assistant CLI")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    init = sub.add_parser("init-db", help="Tạo CSDL SQLite theo schema")
    init.add_argument("path", help="Ví dụ data/bid.sqlite3")
    args = p.parse_args(argv)
    if args.cmd == "init-db":
        connect(args.path).close()
        print(f"Đã tạo {args.path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
