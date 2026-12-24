"""Kho năng lực tối thiểu (hạng mục 1.9): nhập bảng kê năng lực theo mẫu TT 79 Mẫu 4A vào SQLite.

Đầu vào là file Excel theo mẫu `bid-ai/mau-bieu/Mau-bang-ke-nang-luc-nha-thau-TT79-4A.xlsx` (bảng tự soạn của nhà
thầu, nên trong nhật ký đối chiếu là nguồn `ncc_tu_soan`: bằng chứng chưa đủ cho tới khi có bản scan pháp lý).
Đọc 3 sheet cần cho rules engine: 05A (hợp đồng tương tự), 07 (hợp đồng không hoàn thành), 08 (tài chính).
Không đọc sheet nhân sự (06: dữ liệu cá nhân). Mỗi lần nhập là một bản chụp theo sha256 file; bản mới nhất là hiện hành.
"""

from __future__ import annotations

import re
from datetime import date, datetime
from pathlib import Path

from bid_core.extract.chuan_hoa import doc_so
from bid_core.parser.document import sha256_file

SQL = """
CREATE TABLE IF NOT EXISTS kho_ban_ke (
  sha256 TEXT PRIMARY KEY, file TEXT NOT NULL, hd_khong_ht_khai TEXT,
  nhap_luc TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS kho_hop_dong (
  id INTEGER PRIMARY KEY, ban_ke TEXT NOT NULL REFERENCES kho_ban_ke, stt TEXT, ten TEXT,
  ngay_ky TEXT, ngay_hoan_thanh TEXT, gia_tri_vnd REAL, ty_le_lien_danh REAL, gia_tri_xet REAL,
  vai_tro TEXT, chu_dau_tu TEXT, chung_loai TEXT, ma_hs TEXT, chung_tu TEXT, tu_danh_gia TEXT
);
CREATE TABLE IF NOT EXISTS kho_hd_khong_ht (
  id INTEGER PRIMARY KEY, ban_ke TEXT NOT NULL REFERENCES kho_ban_ke, nam INTEGER, mo_ta TEXT,
  chu_dau_tu TEXT, nguyen_nhan TEXT
);
CREATE TABLE IF NOT EXISTS kho_tai_chinh (
  ban_ke TEXT NOT NULL REFERENCES kho_ban_ke, nam INTEGER NOT NULL, tong_tai_san REAL, tong_no REAL,
  doanh_thu REAL, PRIMARY KEY (ban_ke, nam)
);
"""


def _ngay(v) -> str | None:
    if v in (None, ""):
        return None
    if isinstance(v, (datetime, date)):
        return v.strftime("%Y-%m-%d")
    if m := re.search(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)", str(v)):  # ISO, có thể kèm giờ
        return m.group(0)
    m = re.search(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", str(v))
    return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else None


def _so(v) -> float | None:
    """Số tiền, tỷ giá: '1.234.567' → 1234567; '26,500' cũng là phân nghìn (tiền VND không có ba số lẻ)."""
    if v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = re.sub(r"[^\d,.-]", "", str(v))
    return doc_so(s.replace(",", "") if re.fullmatch(r"[1-9]\d{0,2}(?:,\d{3})+", s) else s)


def _ty_le(v) -> float | None:
    """'40', '40,5%' hoặc 0,4 → tỷ lệ 0–1. Chữ số lẻ theo kiểu Việt Nam (dấu phẩy)."""
    s = str(v if v is not None else "")
    x = float(v) if isinstance(v, (int, float)) else doc_so(re.sub(r"[^\d,.-]", "", s))
    if x is None:
        return None
    return x / 100 if x > 1 or "%" in s else x


def _nam(v) -> int | None:
    m = re.search(r"(?<!\d)(?:19|20)\d{2}(?!\d)", str(v or ""))
    return int(m.group()) if m else None


def doc_bang_ke(xlsx: str | Path) -> dict:
    """Đọc bảng kê → {hop_dong, hd_khong_ht, hd_khong_ht_khai, tai_chinh}. Bỏ dòng ví dụ 'VD' và dòng trống."""
    from openpyxl import load_workbook

    wb = load_workbook(xlsx, data_only=True)
    hop_dong = []
    for r in wb["05A_HD_tuong_tu"].iter_rows(min_row=6, values_only=True):
        if str(r[0]).strip().upper() == "VD" or not (r[1] or r[4]):
            continue
        gia = _so(r[4])
        if gia is not None:
            gia *= _so(r[5]) or 1  # tỷ giá trống = VND (như công thức cột G)
        tl = _ty_le(r[9])
        hop_dong.append({
            "stt": None if r[0] is None else str(r[0]), "ten": r[1], "ngay_ky": _ngay(r[2]),
            "ngay_hoan_thanh": _ngay(r[3]), "gia_tri_vnd": gia, "ty_le_lien_danh": tl,
            "gia_tri_xet": None if gia is None else gia * (1 if tl is None else tl),  # liên danh/phụ: chỉ phần đảm nhận
            "vai_tro": r[7], "chu_dau_tu": r[12], "chung_loai": r[15], "ma_hs": None if r[16] is None else str(r[16]),
            "chung_tu": r[20], "tu_danh_gia": r[21]})
    ws = wb["07_HD_khong_HT"]
    khai = ws["C4"].value
    hd_khong_ht = [{"nam": _nam(r[1]), "mo_ta": r[3], "chu_dau_tu": r[4], "nguyen_nhan": r[6]}
                   for r in ws.iter_rows(min_row=6, values_only=True) if r[1] or r[3]]
    ws = wb["08_Tai_chinh"]
    tai_chinh = []
    for c in "BCD":
        nam = _so(ws[f"{c}6"].value)
        if nam:
            tai_chinh.append({"nam": int(nam), "tong_tai_san": _so(ws[f"{c}7"].value),
                              "tong_no": _so(ws[f"{c}8"].value), "doanh_thu": _so(ws[f"{c}10"].value)})
    return {"hop_dong": hop_dong, "hd_khong_ht": hd_khong_ht, "hd_khong_ht_khai": khai, "tai_chinh": tai_chinh}


def nhap(conn, xlsx: str | Path) -> dict:
    """Nhập bảng kê vào SQLite (bỏ qua nếu file y hệt đã nhập). Trả tóm tắt số dòng."""
    conn.executescript(SQL)
    p = Path(xlsx)
    sha = sha256_file(p)
    bk = doc_bang_ke(p)
    da_co = conn.execute("SELECT 1 FROM kho_ban_ke WHERE sha256=?", (sha,)).fetchone()
    if not da_co:
        with conn:
            conn.execute("INSERT INTO kho_ban_ke (sha256, file, hd_khong_ht_khai) VALUES (?, ?, ?)",
                         (sha, str(p), bk["hd_khong_ht_khai"]))
            for h in bk["hop_dong"]:
                conn.execute(f"INSERT INTO kho_hop_dong (ban_ke, {', '.join(h)}) VALUES (?{', ?' * len(h)})",
                             (sha, *h.values()))
            for h in bk["hd_khong_ht"]:
                conn.execute("INSERT INTO kho_hd_khong_ht (ban_ke, nam, mo_ta, chu_dau_tu, nguyen_nhan) "
                             "VALUES (?, ?, ?, ?, ?)", (sha, *h.values()))
            for t in bk["tai_chinh"]:
                conn.execute("INSERT INTO kho_tai_chinh (ban_ke, nam, tong_tai_san, tong_no, doanh_thu) "
                             "VALUES (?, ?, ?, ?, ?)", (sha, *t.values()))
    return {"sha256": sha, "file": str(p), "da_co": bool(da_co), "so_hop_dong": len(bk["hop_dong"]),
            "so_hd_khong_ht": len(bk["hd_khong_ht"]), "so_nam_tai_chinh": len(bk["tai_chinh"])}


def hien_hanh(conn) -> dict | None:
    """Bảng kê nhập gần nhất, cùng cấu trúc `doc_bang_ke` + sha256/file. Chưa nhập gì → None."""
    conn.executescript(SQL)
    r = conn.execute("SELECT sha256, file, hd_khong_ht_khai FROM kho_ban_ke ORDER BY nhap_luc DESC, rowid DESC "
                     "LIMIT 1").fetchone()
    if not r:
        return None
    sha = r[0]

    def rows(sql):
        cur = conn.execute(sql, (sha,))
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, x)) for x in cur.fetchall()]

    return {"sha256": sha, "file": r[1], "hd_khong_ht_khai": r[2],
            "hop_dong": rows("SELECT stt, ten, ngay_ky, ngay_hoan_thanh, gia_tri_vnd, ty_le_lien_danh, gia_tri_xet, "
                             "vai_tro, chu_dau_tu, chung_loai, ma_hs, chung_tu, tu_danh_gia FROM kho_hop_dong "
                             "WHERE ban_ke=? ORDER BY id"),
            "hd_khong_ht": rows("SELECT nam, mo_ta, chu_dau_tu, nguyen_nhan FROM kho_hd_khong_ht WHERE ban_ke=? "
                                "ORDER BY id"),
            "tai_chinh": rows("SELECT nam, tong_tai_san, tong_no, doanh_thu FROM kho_tai_chinh WHERE ban_ke=? "
                              "ORDER BY nam")}
