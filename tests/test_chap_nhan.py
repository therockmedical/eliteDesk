"""Kiểm giới hạn "chấp nhận được" trên bảng đáp ứng đã điền (hạng mục 1.8)."""

import json

import openpyxl

from bid_core.extract.chap_nhan import kiem

HDR = ["STT", "Mã phần (lô)", "Tên phần (lô) / Hàng hóa", "Nhóm yêu cầu", "Nhóm phụ / Bộ phận", "Tên thông số",
       "Toán tử", "Giá trị / Ngưỡng E-HSMT", "Đơn vị", "Yêu cầu nguyên văn (E-HSMT)", "Nguồn tham chiếu",
       "Đề xuất chào thầu (Model + Giá trị + Trang Catalô)",
       "Đánh giá (Đạt / Chấp nhận được / Không đạt) & Ghi chú", "block_id", "Kiểm quote", "Giá trị chuẩn hóa (code)"]


def _goi(tmp_path, dong, nguong=30, ap_dung=True, co_ban=("CV:9",)):
    ed = tmp_path / "_parsed" / "extract"
    ed.mkdir(parents=True)
    cn = {"ap_dung": ap_dung, "nguong_phan_tram": nguong,
          "bang_chung": [{"block_id": "CIII:5"}] if ap_dung else []}
    kq = {"ma_tbmt": "IB0000000001", "phuong_phap_danh_gia": {"chap_nhan_duoc": cn},
          "yeu_cau": [{"block_id": b, "loai_tieu_chi": "co_ban"} for b in co_ban]}
    (ed / "ket_qua.json").write_text(json.dumps(kq), encoding="utf-8")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "TSKT_SoSanh"
    ws.append(HDR)
    for i, (ma, nhom, dg, bid) in enumerate(dong, 1):
        ws.append([i, ma, "", nhom, "", f"TS{i}", "", "", "", "", "", "", dg, bid, "", ""])
    wb.save(ed / "TSKT_SO_SANH.xlsx")
    return tmp_path


def test_nhom_vuot_nguong_va_dong_sai_loai(tmp_path):
    dong = ([("P1", "Kỹ thuật", "Đạt", "CV:1")] * 6 + [("P1", "Kỹ thuật", "Chấp nhận được - sai số nhỏ", "CV:2")] * 3
            + [("P1", "Kỹ thuật", "Chấp nhận được", "CV:9")]  # 4/10 = 40% > 30%, và CV:9 là tiêu chí cơ bản
            + [("P1", "Cấu hình", "Đạt", "CV:3")] * 7 + [("P1", "Cấu hình", "Chấp nhận được", "CV:4")] * 3  # 30%
            + [("P1", "Cấu hình", "Không áp dụng", "CV:5"), ("P1", "Cấu hình", "", "CV:6")])
    r = kiem(_goi(tmp_path, dong))
    assert r["nguong_phan_tram"] == 30 and r["nguon_nguong"] == "CIII:5"
    assert [(g["nhom"], g["chap_nhan_duoc"], g["so_dong"]) for g in r["nhom_vuot_nguong"]] == [("Kỹ thuật", 4, 10)]
    cau_hinh = next(g for g in r["nhom"] if g["nhom"] == "Cấu hình")
    assert cau_hinh["so_dong"] == 10 and cau_hinh["ty_le_phan_tram"] == 30.0  # bằng ngưỡng: không vượt
    assert [d["block_id"] for d in r["dong_sai_loai"]] == ["CV:9"]
    assert r["so_dong_chua_danh_gia"] == 1 and r["can_xem"]
    assert (tmp_path / "_parsed" / "extract" / "kiem_chap_nhan_duoc.json").exists()


def test_khong_doc_duoc_nguong(tmp_path):
    dong = [("P1", "Kỹ thuật", "Đạt", "CV:1"), ("P1", "Kỹ thuật", "Chấp nhận được", "CV:2")]
    r = kiem(_goi(tmp_path, dong, nguong=None, ap_dung=False, co_ban=()))
    assert r["nhom_vuot_nguong"] == [] and r["can_xem"] and r["ghi_chu"]


def test_dat_het_khong_can_xem(tmp_path):
    r = kiem(_goi(tmp_path, [("P1", "Kỹ thuật", "Đạt", "CV:1")] * 4))
    assert not r["can_xem"] and r["nhom"][0]["chap_nhan_duoc"] == 0
