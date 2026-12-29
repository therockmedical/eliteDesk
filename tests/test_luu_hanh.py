"""Hạng mục 2.7: kiểm phân loại, số lưu hành. Giấy tờ trong test là giả."""

import json
from datetime import date

import pytest
from openpyxl import load_workbook

from bid_core import boc_tach
from bid_core import luu_hanh as lh

DONG = date(2027, 1, 15)
NOI_DUNG = {"so": "2400001", "ngay": "11/12/2024", "loai": "C", "chung_loai": "ABC-100", "chu_so_huu_thiet_bi": "Hãng Thử",
            "nuoc_san_xuat": "JAPAN", "chu_so_huu_so_luu_hanh": "Công ty Thử"}


@pytest.fixture
def lam(tmp_path, monkeypatch):
    """lam(luu_hanh={...}, phan_loai={...}, **món) → kết quả kiểm một món; câu trích có '(lệch)' là không khớp."""
    (tmp_path / "giay.pdf").write_bytes(b"x")
    monkeypatch.setattr(boc_tach, "kiem_trich",
                        lambda f, ra, trang, q: boc_tach.LECH if "(lệch)" in q else boc_tach.KHOP)

    def giay(d, o, **k):
        if d is None:
            return {}
        gia_tri = {k: v for k, v in {**NOI_DUNG, **d}.items() if k in o and v}
        return {"nguon": "giay.pdf", **k, **{k: {"gia_tri": v, "trang": 1, "quote": f"ghi {v}" + d.get("_q", "")}
                                               for k, v in gia_tri.items()}}

    def chay(luu_hanh=(), phan_loai=(), dong=DONG, **mon):
        l, p = (None if x is None else dict(x) for x in (luu_hanh, phan_loai))
        m = {"ma": "P1", "ten": "Máy thử", "loai_hang": "tbyt", "model": "ABC-100", "hang": "Hãng Thử", "xuat_xu": "Nhật Bản",
             "nguon_goc": "nhap_khau", "phan_loai": giay(p, lh.O_PHAN_LOAI),
             "luu_hanh": giay(l, lh.O_LUU_HANH, loai_giay=(l or {}).get("loai_giay", "dklh")),
             "tra_cuu_cong": {"ngay": "02/01/2027", "url": "https://vi.du", "ket_qua": "con_hieu_luc"}, **mon}
        return lh.kiem_mon(m, dong, tmp_path, tmp_path)

    return chay


def _co(r, muc):
    return " | ".join(c["noi_dung"] for c in r["co"] if c["muc"] == muc)


def test_du_giay_dung_may(lam):
    r = lam()
    assert (r["ket_luan"], r["loai"], r["so_luu_hanh"], r["ngay_cap"]) == (lh.DAT, "C", "2400001", "11/12/2024"), r["co"]


@pytest.mark.parametrize("lh_, pl, muc, chu, can_cu", [
    (None, (), "chan", "Số lưu hành: chưa có bằng chứng", "Điều 22"),
    ((), None, "can_xem", "Bản kết quả phân loại: chưa có bằng chứng", "Điều 5"),
    ({"loai_giay": "cong_bo"}, (), "chan", "Loại C phải có giấy chứng nhận đăng ký lưu hành", "Điều 21"),
    ({"loai": "B"}, {"loai": "B"}, "can_xem", "Loại B dùng số công bố", "Điều 21"),
    ({"loai": "B"}, (), "chan", "loại khác nhau", "Điều 38"),
    ({"chung_loai": "ABC-900"}, (), "chan", "không thấy model chào", "Điều 29"),
    ({"chung_loai": "ABC-100VE"}, (), "can_xem", "xác nhận bằng văn bản", "Điều 29"),
    ({"ngay": "20/01/2027"}, (), "chan", "sau ngày đóng thầu", "Điều 22"),
    ({"het_han": "01/01/2027"}, (), "chan", "hết giá trị ngày 01/01/2027", ""),
    ({"nuoc_san_xuat": "CHINA"}, (), "can_xem", "nước sản xuất CHINA", "Điều 32"),
    ({"chu_so_huu_thiet_bi": "Đơn vị Khác"}, (), "can_xem", "chủ sở hữu thiết bị là", "Điều 29"),
    ({"loai_giay": "gpnk", "ngay": "01/06/2021"}, (), "chan", "30/06/2025", "Điều 76"),
    ({"loai_giay": "phan_loai_cd", "ngay": "01/06/2021"}, (), "chan", "30/06/2025", "Điều 76"),
    ({"loai_giay": "dang_ky_ivd", "ngay": "01/06/2018"}, (), "chan", "30/06/2025", "Điều 76"),
    ({"loai_giay": "dang_ky_ivd", "ngay": "01/06/2020"}, (), "can_xem", "chép ngày hết hạn", "Điều 76"),
])
def test_co(lam, lh_, pl, muc, chu, can_cu):
    r = lam(luu_hanh=lh_, phan_loai=pl)
    c = [x for x in r["co"] if x["muc"] == muc and chu in x["noi_dung"]]
    assert c and c[0]["can_cu"].startswith(can_cu) and r["ket_luan"] == muc, r["co"]


def test_giay_cu_truoc_2022(lam):
    r = lam(luu_hanh={"ngay": "01/06/2021"})
    assert r["ket_luan"] == lh.DAT  # hàng nhập khẩu có số lưu hành cũ: không thời hạn (điểm a khoản 3 Điều 76)
    r = lam(luu_hanh={"ngay": "01/06/2021"}, nguon_goc="trong_nuoc")
    assert "chép ngày hết hạn" in _co(r, "can_xem")
    r = lam(luu_hanh={"loai": "B", "ngay": "01/06/2021"}, phan_loai={"loai": "B"})
    assert r["ket_luan"] == lh.DAT and "vẫn có giá trị" in _co(r, "tham_khao")


def test_chua_co_ngay_dong_thau_thi_khong_ket_luan_het_han(lam):
    r = lam(luu_hanh={"het_han": "01/01/2027"}, dong=None)
    assert r["ket_luan"] == lh.CAN_XEM and "chưa có ngày đóng thầu" in _co(r, "can_xem")


def test_cau_trich_lech_khong_duoc_dung(lam):
    r = lam(luu_hanh={"_q": " (lệch)"})
    assert r["so_luu_hanh"] == "" and r["ket_luan"] == lh.CAN_XEM and "không dùng" in _co(r, "can_xem")


def test_tra_cuu_cong(lam):
    assert "Chưa tra trên cổng" in _co(lam(tra_cuu_cong={}), "can_xem")
    r = lam(tra_cuu_cong={"ngay": "02/01/2027", "url": "https://vi.du", "ket_qua": "thu_hoi"})
    assert r["ket_luan"] == lh.CHAN


def test_loai_hang_khong_phai_tbyt(lam):
    assert lam(loai_hang="phan_mem")["ket_luan"] == "khong_ap_dung"
    assert lam(loai_hang="khong_phai_tbyt", ly_do="Vật tư điện")["ket_luan"] == "khong_ap_dung"
    assert lam(loai_hang="khong_phai_tbyt")["ket_luan"] == lh.CAN_XEM
    r = lam(luu_hanh=None, phan_loai=None, loai_hang="")
    assert r["ket_luan"] == lh.CAN_XEM and len(r["co"]) == 1


@pytest.mark.parametrize("model, giay, kq", [
    ("ABC-100", "ABC 100", "dung"), ("Máy 750VE", "Máy 750", "dong_may"), ("Dòng X MX9", "Dòng X", "dong_may"),
    ("X1", "X10", "khac"), ("ABC-100", "XYZ-100", "khac"),
])
def test_chung_loai(model, giay, kq):
    assert lh.chung_loai_khop(model, "", [giay]) == kq


def test_phieu_tu_file_chao_va_xuat_excel(tmp_path):
    dong = [{"ten": "Máy thử", "model": "ABC-100", "hang": "Hãng Thử", "may_chinh": True, "vai_tro": "máy chính"},
            {"ten": "Cáp", "hang": "Hãng Thử", "may_chinh": False, "vai_tro": "phụ kiện"},
            {"ten": "Màn hình", "hang": "Hãng Khác", "may_chinh": False, "vai_tro": "phụ kiện"},
            {"ten": "Gel", "hang": "", "may_chinh": False, "vai_tro": "mua ngoài"},
            {"ten": "Tài liệu HDSD", "hang": "", "may_chinh": False, "vai_tro": "mua ngoài"}]
    chao, phieu = tmp_path / "chao.json", tmp_path / "ra" / "phieu.json"
    chao.write_text(json.dumps({"ma_phan": "P1", "cau_hinh": dong}), encoding="utf-8")
    r = lh.lap_phieu([chao], phieu)
    assert r["loi"] == [] and r["mon"] == ["P1: Máy thử", "P1: Màn hình", "P1: Gel"]
    assert "không ghi đè" in lh.lap_phieu([chao], phieu)["loi"][0]
    r = lh.kiem(phieu)
    assert r["tong_hop"] == {"Có điểm chặn": 1, "Cần xem": 2}
    assert load_workbook(r["file"]).sheetnames == ["Tong_hop", "Chi_tiet"]
    p = json.loads(phieu.read_text(encoding="utf-8")) | {"ngay_dong_thau": "2027-01-15"}
    phieu.write_text(json.dumps(p), encoding="utf-8")
    assert "dd/mm/yyyy" in lh.kiem(phieu)["loi"][0]
