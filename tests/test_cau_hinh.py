import sqlite3

import pytest
from openpyxl import Workbook

from bid_core.cau_hinh import khoa
from bid_core.db import connect

HDR = ["Mã phần", "Cấp", "Vai trò", "Tên hàng hóa", "Hãng", "Model", "Xuất xứ", "SL", "ĐVT", "STT TSKT",
       "Bằng chứng", "Ghi chú", "Xác nhận"]


def _xlsx(tmp_path, dong, ten="ch.xlsx"):
    wb = Workbook()
    ws = wb.active
    ws.title = "CauHinh_Chao"
    ws.append(HDR)
    for d in dong:
        ws.append(d)
    p = tmp_path / ten
    wb.save(p)
    return p


DONG = [
    ["PP1", 0, "máy chính", "Máy A", "Hãng X", "M1", "Nhật Bản", 1, "bộ", 7, "Giấy ĐKLH 1 (pháp lý); Spec (hãng) tr.3", "", ""],
    ["PP1", 1, "phụ kiện tiêu chuẩn", "  Cáp", "Hãng X", "", "", 1, "bộ", 8, "Báo giá (NCC)", "", ""],
    ["PP1", 1, "vật tư ban đầu", "  Giấy in", "", "", "", 5, "cuộn", 9, "", "", ""],
    ["PP2", 0, "máy chính", "Máy B", "Hãng Y", "M2", "Đức", 1, "bộ", 70, "TD (hãng) https://vd.vn/a.pdf, tải 01/12", "", ""],
]


def test_khoa_cau_hinh(tmp_path):
    conn = connect(":memory:")
    r = khoa(conn, "IB2600000001", _xlsx(tmp_path, DONG), "Người duyệt")
    assert r["PP1"]["phien_ban"] == 1 and r["PP1"]["so_dong"] == 3
    assert r["PP1"]["chua_co_bang_chung"] == ["Giấy in"]
    rows = conn.execute("SELECT id, parent_id, bang_chung FROM dong_cau_hinh WHERE ma_phan='PP1' ORDER BY id").fetchall()
    assert rows[1][1] == rows[0][0] and rows[0][1] is None  # phụ kiện là con của máy chính
    assert '"phap_ly"' in rows[0][2] and '"hang"' in rows[0][2] and '"ncc_tu_soan"' in rows[1][2]
    assert '"url": "https://vd.vn/a.pdf"' in conn.execute(
        "SELECT bang_chung FROM dong_cau_hinh WHERE ma_phan='PP2'").fetchone()[0]
    # Đã khóa: không sửa được
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE dong_cau_hinh SET model='M9' WHERE ma_phan='PP1'")
    # Khóa lại file y hệt: không tạo phiên bản mới
    assert khoa(conn, "IB2600000001", _xlsx(tmp_path, DONG), "Người duyệt")["PP1"].get("da_co")
    # Sửa một dòng → phiên bản 2, mã băm khác; PP2 không đổi giữ v1
    d2 = [x[:] for x in DONG]
    d2[0][5] = "M1-plus"
    r2 = khoa(conn, "IB2600000001", _xlsx(tmp_path, d2, "ch2.xlsx"), "Người duyệt")
    assert r2["PP1"]["phien_ban"] == 2 and r2["PP1"]["sha256"] != r["PP1"]["sha256"]
    assert r2["PP2"].get("da_co")
    assert conn.execute("SELECT COUNT(*) FROM nhat_ky WHERE hanh_dong='khoa'").fetchone()[0] == 3


def test_khoa_chuan_hang(tmp_path):
    wb = Workbook()
    ws = wb.active
    ws.title = "CauHinh_ChuanHang"
    ws.append(HDR)
    ws.append(["MX9", 0, "máy chính", "X-quang di động", "Shimadzu", "MX9", "Nhật Bản", 1, "bộ", "", "Spec (hãng) tr.3",
               "catalogue 2024", ""])
    ws.append(["MX9", 1, "phụ kiện tiêu chuẩn", "  Bóng", "Shimadzu", "U163C", "Nhật Bản", 1, "cái", "P-01",
               "Spec (hãng) tr.5", "", ""])
    p = tmp_path / "mx9.xlsx"
    wb.save(p)
    conn = connect(":memory:")
    r = khoa(conn, "-", p, "Người duyệt", "chuan_hang")
    assert r["MX9"]["phien_ban"] == 1 and not r["MX9"]["chua_co_bang_chung"]
    row = conn.execute("SELECT ma_tbmt, giai_doan, nguon FROM dong_cau_hinh WHERE model='U163C'").fetchone()
    assert row == (None, "chuan_hang", "Mã hàng P-01")
    assert khoa(conn, "-", p, "Người duyệt", "chuan_hang")["MX9"].get("da_co")
