"""Chạy tự kiểm năng lực (Bảng số 01) trên nhiều gói, xuất một bảng để người soát (đo 1.10).

    python eval/nlkn_bang.py HSMT-HSDT --db <sqlite có bảng kê> --out <file.xlsx> [--toi-da-phan 3]

Gói một phần: một lần đánh giá. Gói nhiều phần (Bảng X): đánh giá riêng từng phần (tối đa `--toi-da-phan` phần
đầu, để bảng gọn), mỗi phần như thể nhà thầu chỉ dự phần đó. Cột "Đánh giá tay" để người soát ghi Đúng/Sai.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def chay_tat_ca(thu_muc: Path, conn, toi_da_phan: int = 3) -> list[dict]:
    from bid_core.extract.goi import load_goi
    from bid_core.extract.nguong_nlkn import nguong
    from bid_core.rules_nlkn import chay

    dong: list[dict] = []
    for d in sorted(p for p in thu_muc.iterdir() if (p / "_parsed" / "package.json").is_file()):
        try:
            goi = load_goi(d)
            ng = nguong(goi)
        except Exception as e:  # noqa: BLE001 — gói parse lỗi: ghi lại, chạy tiếp
            dong.append({"ma_tbmt": d.name, "phan": "", "tieu_chi": "", "ket_qua": "loi", "chi_tiet": str(e)})
            continue
        ten = (goi.summary.get("meta") or {}).get("ten_goi_thau", "")
        cac_phan = sorted(ng.get("theo_phan") or {})[:toi_da_phan] if ng.get("dung_bang_x") else [None]
        for p in cac_phan:
            kq = chay(d, conn, [p] if p else None)
            for k in kq.get("tieu_chi", []):
                nguon = k["nguong"] if isinstance(k["nguong"], list) else [k["nguong"]] if k["nguong"] else []
                dong.append({"ma_tbmt": goi.ma_tbmt, "ten_goi": ten, "phan": p or "", "tieu_chi": k["tieu_chi"],
                             "ten_tieu_chi": k["ten"], "ket_qua": k["ket_qua"], "chi_tiet": k["chi_tiet"],
                             "luu_y": k.get("luu_y") or "",
                             "nguon_hsmt": " | ".join(f"[{n['block_id']}] {n['quote']}" for n in nguon)})
    return dong


def xuat(dong: list[dict], out: Path) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font

    cot = [("ma_tbmt", "Mã TBMT", 15), ("ten_goi", "Tên gói", 40), ("phan", "Phần", 15), ("tieu_chi", "Tiêu chí", 9),
           ("ten_tieu_chi", "Nội dung", 30), ("ket_qua", "Kết quả máy", 14), ("chi_tiet", "Chi tiết", 60),
           ("luu_y", "Lưu ý", 40), ("nguon_hsmt", "Ngưỡng trong HSMT (block_id + nguyên văn)", 60),
           (None, "Đánh giá tay (Đúng / Sai: lý do)", 30)]
    wb = Workbook()
    ws = wb.active
    ws.title = "NLKN"
    ws.append([c[1] for c in cot])
    for i, (_, _, w) in enumerate(cot, 1):
        ws.column_dimensions[ws.cell(1, i).column_letter].width = w
        ws.cell(1, i).font = Font(bold=True)
    for r in dong:
        ws.append([r.get(k, "") if k else "" for k, _, _ in cot])
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    wb.save(out)


def main() -> int:
    from bid_core.db import connect

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("thu_muc", type=Path)
    ap.add_argument("--db", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--toi-da-phan", type=int, default=3)
    a = ap.parse_args()
    conn = connect(a.db)
    dong = chay_tat_ca(a.thu_muc, conn, a.toi_da_phan)
    xuat(dong, a.out)
    dem: dict[str, int] = {}
    for r in dong:
        dem[r["ket_qua"]] = dem.get(r["ket_qua"], 0) + 1
    print(f"{len({r['ma_tbmt'] for r in dong})} gói, {len(dong)} dòng: {dem} → {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
