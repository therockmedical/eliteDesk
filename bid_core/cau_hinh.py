"""Cấu hình chào tối thiểu (hạng mục 1.18): nhập sheet `CauHinh_Chao` đã duyệt vào `dong_cau_hinh` và khóa bằng mã băm.

Đầu vào là bảng cấu hình chào (Excel) đã được người duyệt xác nhận: mỗi dòng có Mã phần, Cấp (0 = máy chính,
1 = phụ kiện/vật tư/phần mềm/tài liệu thuộc máy chính gần nhất phía trên), Hãng, Model, Xuất xứ, SL, ĐVT, STT TSKT
đáp ứng và Bằng chứng. Mỗi lần khóa tạo một phiên bản mới cho từng (gói, phần); mã băm tính trên nội dung chuẩn hóa
của mọi dòng của phần đó, nên sửa sau khi khóa phải khóa lại thành phiên bản mới (spec 3.4.1.5, quy tắc 8).
Thư viện cấu hình chuẩn hãng (1.19) dùng cùng cách: sheet `CauHinh_ChuanHang`, cột đầu là mã model thay cho mã
phần, cột thứ 10 là mã hàng (part no) của hãng thay cho STT TSKT, giai đoạn `chuan_hang`, không gắn gói thầu; cột Ghi chú nên ghi ngày/phiên bản catalogue.
Nội dung cấu hình là HSDT: CSDL và file ở `data/`, không commit.
"""

from __future__ import annotations

import hashlib
import json
import re
from contextlib import closing
from pathlib import Path

COT = ("ma_phan", "cap", "vai_tro", "ten", "hang", "model", "xuat_xu", "so_luong", "don_vi", "stt_tskt",
       "bang_chung", "ghi_chu")

_LOAI_NGUON = (("pháp lý", "phap_ly"), ("(hãng", "hang"), ("(ncc", "ncc_tu_soan"), ("báo giá", "ncc_tu_soan"))


def _loai_nguon(s: str) -> str:
    t = s.lower()
    return next((v for k, v in _LOAI_NGUON if k in t), "khac")


def _bang_chung(s) -> list[dict]:
    """'A (pháp lý); B (hãng) tr.3' → [{mo_ta, loai_nguon, url?}]. Trống → [] (= chưa có bằng chứng)."""
    out = []
    for phan in re.split(r";\s*", str(s or "").strip()):
        if not phan:
            continue
        d = {"mo_ta": phan, "loai_nguon": _loai_nguon(phan)}
        if m := re.search(r"https?://\S+?(?=,|\s|$)", phan):
            d["url"] = m.group(0)
        out.append(d)
    return out


def _so(v) -> float | None:
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None


def doc(xlsx: str | Path, sheet: str = "CauHinh_Chao") -> list[dict]:
    """Đọc sheet cấu hình chào → danh sách dòng (giữ thứ tự). Dòng tiêu đề và dòng trống bị bỏ."""
    from openpyxl import load_workbook

    with closing(load_workbook(xlsx, read_only=True, data_only=True)) as wb:  # không giữ file mở trên Windows
        rows = list(wb[sheet].iter_rows(min_row=2, values_only=True))
    dong = []
    for r in rows:
        r = (list(r) + [None] * len(COT))[: len(COT)]
        if not r[0] or not r[3]:
            continue
        d = {k: (str(v).strip() if v is not None else "") for k, v in zip(COT, r, strict=True)}
        d["cap"] = int(_so(d["cap"]) or 0)
        d["so_luong"] = _so(d["so_luong"])
        dong.append(d)
    return dong


def _ma_bam(dong: list[dict]) -> str:
    return hashlib.sha256(json.dumps(dong, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


_COT_SO = ("vai_tro", "hang", "model", "xuat_xu", "so_luong", "don_vi", "bang_chung", "nguon", "ghi_chu")


def khac_biet(conn, ma_tbmt: str | None, phan: str, giai_doan: str, cu: int, moi: int) -> dict:
    """Bảng khác biệt giữa hai phiên bản đã khóa: {tu_phien_ban, them, bot, doi}. Dòng ghép theo tên hàng hóa (và
    thứ tự lần xuất hiện nếu trùng tên), nên đổi tên là một dòng bớt và một dòng thêm."""
    def _dong(pb: int) -> dict[tuple[str, int], dict]:
        out: dict[tuple[str, int], dict] = {}
        for ten, *v in conn.execute(
                "SELECT ten_goc, vai_tro, hang, model, xuat_xu, so_luong, don_vi, bang_chung, nguon, delta FROM"
                " dong_cau_hinh WHERE ma_tbmt IS ? AND ma_phan=? AND giai_doan=? AND phien_ban=? ORDER BY id",
                (ma_tbmt, phan, giai_doan, pb)):
            out[(ten, sum(k[0] == ten for k in out))] = dict(zip(_COT_SO, v, strict=True))
        return out

    a, b = _dong(cu), _dong(moi)
    doi = [{"ten": k[0], "cot": c, "cu": a[k][c], "moi": b[k][c]} for k in b if k in a for c in _COT_SO
           if a[k][c] != b[k][c]]
    return {"tu_phien_ban": cu, "them": [k[0] for k in b if k not in a], "bot": [k[0] for k in a if k not in b],
            "doi": doi}


SHEET = {"chao": "CauHinh_Chao", "chuan_hang": "CauHinh_ChuanHang"}


def khoa(conn, ma_tbmt: str | None, xlsx: str | Path, nguoi: str, giai_doan: str = "chao") -> dict:
    """Nhập và khóa cấu hình của mọi phần (hoặc model, với `chuan_hang`) trong file.

    Trả {phan: {phien_ban, so_dong, sha256, chua_co_bang_chung, khac_biet?}}; nội dung y hệt phiên bản mới nhất →
    `da_co`. Quay lại nội dung của một phiên bản cũ hơn vẫn là phiên bản mới. Lỗi giữa chừng thì không khóa phần nào.
    """
    sheet = SHEET[giai_doan]
    dong = doc(xlsx, sheet)
    if not dong:
        return {"loi": f"Sheet {sheet} không có dòng nào"}
    with conn:
        return _khoa(conn, None if giai_doan == "chuan_hang" else ma_tbmt, dong, xlsx, nguoi, giai_doan)


def _khoa(conn, ma_tbmt: str | None, dong: list[dict], xlsx: str | Path, nguoi: str, giai_doan: str) -> dict:
    if ma_tbmt is not None:
        conn.execute("INSERT OR IGNORE INTO goi_thau (ma_tbmt) VALUES (?)", (ma_tbmt,))
    goc = ma_tbmt or "chuan"
    theo_phan: dict[str, list[dict]] = {}
    for d in dong:
        theo_phan.setdefault(d["ma_phan"], []).append(d)
    kq = {}
    for phan, ds in theo_phan.items():
        sha = _ma_bam(ds)
        cu = conn.execute(
            "SELECT phien_ban, sha256_khoa FROM dong_cau_hinh WHERE ma_tbmt IS ? AND ma_phan=? AND giai_doan=?"
            " ORDER BY phien_ban DESC LIMIT 1", (ma_tbmt, phan, giai_doan)).fetchone()
        if cu and cu[1] == sha:
            kq[phan] = {"phien_ban": cu[0], "so_dong": len(ds), "sha256": sha, "da_co": True}
            continue
        pb = 1 + (cu[0] if cu else 0)
        cha = None
        thieu = []
        for i, d in enumerate(ds, 1):
            id_ = f"{goc}|{phan}|{giai_doan}|v{pb}|{i:03d}"
            parent = None if d["cap"] == 0 else cha
            if d["cap"] == 0:
                cha = id_
            bc = _bang_chung(d["bang_chung"])
            if not bc:
                thieu.append(d["ten"])
            conn.execute(
                "INSERT INTO dong_cau_hinh (id, parent_id, ma_tbmt, ma_phan, giai_doan, vai_tro, ten_goc, hang, model,"
                " xuat_xu, so_luong, don_vi, bang_chung, nguon, delta, xac_nhan_boi, xac_nhan_luc, phien_ban,"
                " sha256_khoa, khoa_luc) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?, datetime('now'), ?,?,"
                " datetime('now'))",
                (id_, parent, ma_tbmt, phan, giai_doan, d["vai_tro"], d["ten"], d["hang"] or None, d["model"] or None,
                 d["xuat_xu"] or None, d["so_luong"], d["don_vi"] or None, json.dumps(bc, ensure_ascii=False),
                 (f"{'TSKT STT' if giai_doan == 'chao' else 'Mã hàng'} {d['stt_tskt']}" if d["stt_tskt"] else None), d["ghi_chu"] or None, nguoi, pb, sha))
        kq[phan] = {"phien_ban": pb, "so_dong": len(ds), "sha256": sha, "chua_co_bang_chung": thieu}
        if cu:
            kq[phan]["khac_biet"] = khac_biet(conn, ma_tbmt, phan, giai_doan, cu[0], pb)
        conn.execute(
            "INSERT INTO nhat_ky (bang, dong_id, hanh_dong, gia_tri_moi, nguoi) VALUES ('dong_cau_hinh', ?, 'khoa', ?, ?)",
            (f"{goc}|{phan}|{giai_doan}|v{pb}", json.dumps(
                {"sha256": sha, "file": Path(xlsx).name, "khac_biet": kq[phan].get("khac_biet")}, ensure_ascii=False), nguoi))
    return kq
