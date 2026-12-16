"""Đối chiếu block_id + quote trong bảng gán nhãn golden với kết quả parser.

Dùng: python scripts/kiem_golden_block_id.py <thư mục gói HSMT> <file gán nhãn .xlsx>
Ví dụ: python scripts/kiem_golden_block_id.py HSMT-HSDT/IB2600622367 project-docs/golden/IB2600622367-gan-nhan.xlsx

In tỉ lệ dòng có block_id tồn tại và quote khớp (khớp mờ ≥ 0,95) với văn bản khối đó. Không ghi gì vào HSMT.
"""

from __future__ import annotations

import sys
from difflib import SequenceMatcher
from pathlib import Path

import openpyxl

from bid_core.parser import parse_package
from bid_core.parser.text import normalize_line

SHEETS = ("Yeu-cau-bat-buoc", "Thong-so", "Co-phap-ly")


def similarity(quote: str, text: str) -> float:
    """Độ khớp của quote trong text (khớp con tốt nhất, 0–1)."""
    q, t = normalize_line(quote).lstrip("'"), normalize_line(text)
    if not q:
        return 0.0
    if q in t:
        return 1.0
    sm = SequenceMatcher(None, q, t, autojunk=False)
    matched = sum(b.size for b in sm.get_matching_blocks())
    return matched / len(q)


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    pkg_dir, xlsx = Path(argv[0]), Path(argv[1])
    pkg = parse_package(pkg_dir, pkg_dir / "_parsed")
    idx = pkg.block_index()
    wb = openpyxl.load_workbook(xlsx, data_only=True)
    total = ok = missing = 0
    bad: list[str] = []
    for name in SHEETS:
        if name not in wb.sheetnames:
            continue
        ws = wb[name]
        head = [str(c.value or "").strip() for c in ws[1]]
        try:
            ci_b = head.index("block_id")
            ci_q = next(i for i, h in enumerate(head) if h.lower().startswith("quote"))
        except (ValueError, StopIteration):
            continue
        for row in ws.iter_rows(min_row=2, values_only=True):
            bid, quote = row[ci_b], row[ci_q]
            if not bid or not quote or str(row[0]).upper().startswith("VÍ DỤ"):
                continue
            total += 1
            # "M4:27|WF:75.1": khối thay thế (cùng nội dung ở nhiều chỗ); quote khớp một khối là đủ
            hits = [h for h in (idx.get(b.strip()) for b in str(bid).split("|") if b.strip()) if h is not None]
            if not hits:
                missing += 1
                bad.append(f"[{name}] {bid}: không có khối này | quote: {str(quote)[:70]}")
                continue
            s, hit = max(((similarity(str(quote), h[1].van_ban), h) for h in hits), key=lambda x: x[0])
            if s >= 0.95:
                ok += 1
            else:
                bad.append(f"[{name}] {bid} ({s:.2f}) quote: {str(quote)[:60]} | khối: {hit[1].van_ban[:60]}")
    print(f"Golden: {total} dòng, khớp {ok}, thiếu khối {missing}, lệch {total - ok - missing}")
    for line in bad[:40]:
        print("  " + line)
    return 0 if total and ok == total else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
