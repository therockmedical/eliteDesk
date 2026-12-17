"""Bảng cổng đo (plan v1.5, "Cổng đo theo giai đoạn"): gộp kết quả chấm mới nhất của từng HSMT trong eval/results/.

    python eval/cong.py            # in bảng, mã thoát 1 nếu chưa đạt cổng 1b

Hạng mục 1.13. Ngưỡng lấy từ plan; "cờ sai trên mỗi HSMT" chưa đo được (golden chỉ gán cờ đúng, chưa gán cờ thừa).
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SO_HSMT_CONG_1 = 10

# (khóa, tên, hướng, ngưỡng cuối 1a, ngưỡng cuối 1b); None = chỉ đo
CHI_SO = [
    ("recall_yeu_cau_llm", "Recall yêu cầu bắt buộc, riêng LLM", ">=", None, 0.95),
    ("recall_yeu_cau_sau_hang_doi", "Recall sau LLM + độ phủ + hàng đợi", ">=", None, 0.99),
    ("recall_loai_tru_va_cot_loi_llm", "Recall loại trừ + thông số cốt lõi, riêng LLM", ">=", None, 0.98),
    ("ty_le_thong_so_sai", "Dòng thông số trích sai", "<=", 0.05, 0.03),
    ("ty_le_quote_khop", "Quote khớp nguồn tự động", ">=", 0.95, 0.98),
    ("quote_khong_khop_ma_khong_needs_review", "Quote không khớp mà không needs_review", "<=", 0, 0),
    # Cận trên: cờ máy gắn mà golden không có (golden chỉ ghi cờ đúng); người duyệt xác nhận từng dòng
    ("co_sai", "Cờ pháp lý sai trên mỗi HSMT (cận trên)", "<=", None, 2),
]


def moi_nhat(thu_muc: Path = ROOT / "eval" / "results") -> dict[str, dict]:
    """Kết quả mới nhất (theo thời điểm chấm) của mỗi mã TBMT.

    File cũ chưa có `thoi_diem` thì lấy giờ sửa file; không so theo tên file (mã commit không có thứ tự).
    """
    out: dict[str, tuple[str, dict]] = {}
    for p in sorted(thu_muc.glob("IB*.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        khoa = (d.get("ngay", ""),
                d.get("thoi_diem") or datetime.fromtimestamp(p.stat().st_mtime).astimezone().isoformat())
        if d["ma_tbmt"] not in out or khoa > out[d["ma_tbmt"]][0]:
            out[d["ma_tbmt"]] = (khoa, d)
    return {k: v[1] for k, v in sorted(out.items())}


def _gia_tri(d: dict, khoa: str):
    if khoa == "ty_le_thong_so_sai":
        return (d.get("thong_so") or {}).get("ty_le_sai")
    if khoa == "co_sai":
        return (d.get("co") or {}).get("thua")
    return d.get(khoa)


def _dat(v, huong, nguong) -> bool | None:
    if nguong is None or v is None:
        return None
    return v >= nguong if huong == ">=" else v <= nguong


def bang(kq: dict[str, dict]) -> dict:
    """Mỗi chỉ số: giá trị kém nhất trên các HSMT (riêng thông số sai: tổng mọi HSMT), đạt cổng 1a / 1b.

    Cổng 1b còn cần đủ 10 HSMT.
    """
    dong = []
    for khoa, ten, huong, n1a, n1b in CHI_SO:
        vals = {ib: _gia_tri(d, khoa) for ib, d in kq.items()}
        co = [v for v in vals.values() if v is not None]
        kem = (min(co) if huong == ">=" else max(co)) if co and len(co) == len(vals) else None  # thiếu gói: chưa đo
        if khoa == "ty_le_thong_so_sai" and kem is not None:
            # Người dùng chốt 17/12/2026: tính theo tổng dòng của mọi HSMT (gói 24 dòng sai 1 đã vượt 3%)
            ts = [d.get("thong_so") or {} for d in kq.values()]
            tong = sum(t.get("bat_duoc", 0) for t in ts)
            kem = round(sum(t.get("sai", 0) for t in ts) / tong, 4) if tong else None
        dong.append({"chi_so": ten, "kem_nhat": kem, "theo_hsmt": vals,
                     "dat_1a": _dat(kem, huong, n1a), "dat_1b": _dat(kem, huong, n1b), "nguong_1b": n1b})
    du_hsmt = len(kq) >= SO_HSMT_CONG_1
    dat_1b = du_hsmt and all(d["dat_1b"] for d in dong)
    return {"so_hsmt": len(kq), "hsmt": list(kq), "can_cho_cong_1": SO_HSMT_CONG_1, "chi_so": dong,
            "dat_cong_1b": dat_1b,
            "con_thieu": ([f"{SO_HSMT_CONG_1 - len(kq)} HSMT có golden"] if not du_hsmt else [])
            + [d["chi_so"] for d in dong if d["dat_1b"] is False]
            + [f"đo {d['chi_so']}" for d in dong if d["nguong_1b"] is not None and d["kem_nhat"] is None]}


def main() -> int:
    r = bang(moi_nhat())
    print(f"HSMT đã chấm: {r['so_hsmt']}/{r['can_cho_cong_1']} ({', '.join(r['hsmt'])})")
    for d in r["chi_so"]:
        v = d["kem_nhat"]
        s = "chưa đo" if v is None else (f"{v:.1%}" if isinstance(v, float) else str(v))
        dat = {True: "đạt", False: "CHƯA ĐẠT", None: "-"}[d["dat_1b"]]
        print(f"- {d['chi_so']}: {s} (ngưỡng 1b {d['nguong_1b']}) → {dat}")
    print("Cổng 1b:", "đạt" if r["dat_cong_1b"] else "chưa đạt; còn thiếu: " + "; ".join(r["con_thieu"]))
    return 0 if r["dat_cong_1b"] else 1


if __name__ == "__main__":
    sys.exit(main())
