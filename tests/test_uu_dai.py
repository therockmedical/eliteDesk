"""Hạng mục 2.8: ưu đãi hàng Việt Nam, ΔG. Ba ví dụ VD1–VD3 do Claude tính tay, chờ người dùng xác nhận; giá là giả."""

import json
import re
from fractions import Fraction

import pytest
from goi_gia import goi_gia
from openpyxl import load_workbook

from bid_core import uu_dai as u
from bid_core.law.corpus import law_wiki_dir


def _hang(gia, d=None, **k):
    """d = tỷ lệ chi phí trong nước (%): khai theo Mẫu 15C, giá trừ thuế = 100."""
    vn = {"xuat_xu": "Việt Nam", "ke_khai_15a": True, "tai_lieu": True,
          "chi_phi": {"gia": 108, "thue": 8, "trong_nuoc": d}} if d is not None else {"xuat_xu": "Nhật Bản"}
    return {"ten": "Máy", "gia": gia, **vn, **k}


def _tinh(*nt, pp="gia_thap_nhat", khoi=None):
    r = u.tinh({"phuong_phap": pp, "nha_thau": [{"ten": t, "hang_hoa": h, **k} for t, h, k in nt]}, khoi)
    return r, {x["ten"]: (x["delta_uu_dai"], x["gia_so_sanh"], x["hang"]) for x in r["nha_thau"]}


def test_vd1_hang_nhap_gap_hang_viet_nam_40():
    # A: 1.000.000.000 x 7,5% = 75.000.000 → 1.075.000.000. B giá 1.050.000.000, không cộng → B hạng 1
    r, x = _tinh(("A", [_hang(1_000_000_000)], {}), ("B", [_hang(1_050_000_000, 40)], {}))
    assert x == {"A": (75_000_000, 1_075_000_000, 2), "B": (0, 1_050_000_000, 1)}
    assert "Khoản 1" in r["can_cu_uu_dai"]


def test_vd2_co_hang_tu_50_va_giam_gia():
    # A nhập khẩu 1.000.000.000 giảm 2% = 980.000.000; +10% = 98.000.000 → 1.078.000.000
    # B 40%: 1.040.000.000 + 2,5% = 26.000.000 → 1.066.000.000. C 50%: 1.070.000.000, không cộng
    _, x = _tinh(("A", [_hang(1_000_000_000)], {"giam_gia_pt": 2}), ("B", [_hang(1_040_000_000, 40)], {}),
                 ("C", [_hang(1_070_000_000, 50)], {}))
    assert x == {"A": (98_000_000, 1_078_000_000, 3), "B": (26_000_000, 1_066_000_000, 1), "C": (0, 1_070_000_000, 2)}


KHOI = goi_gia([("CV:1", "Tính năng 1: hệ số K = 0.02"), ("CV:2", "Tính năng 2: hệ số K = 0.02"),
                ("M4:1", "Giao muộn mỗi ngày cộng 1.000.000 đồng")]).khoi


def _k(b, **k):
    return {"ten": f"Tính năng {b}", "dau": "-", "he_so": "0.02", "hang": 1, "block_id": b, "bang_chung": "catalogue tr.3", **k}


def test_vd3_gia_danh_gia_hai_tinh_nang_vuot_troi():
    # Dạng công thức IB2600622133: GĐG = G + ΔG + ΔƯĐ, ΔG = −(0,02 + 0,02) x Gi
    # A nhập 1.000.000.000: ΔG = −40.000.000; ưu đãi +7,5% = 75.000.000 → 1.035.000.000. B 40%: 1.030.000.000
    _, x = _tinh(("A", [_hang(1_000_000_000)], {"delta_g": [_k("CV:1"), _k("CV:2")]}),
                 ("B", [_hang(1_030_000_000, 40)], {}), pp="gia_danh_gia", khoi=KHOI)
    assert x == {"A": (75_000_000, 1_035_000_000, 2), "B": (0, 1_030_000_000, 1)}


def test_delta_g_chi_tinh_khi_co_khoi_so_va_bang_chung():
    ds = [_k("CV:9"), _k("CV:1", he_so="0.03"), _k("CV:1", bang_chung=""), _k(""),
          {"ten": "Giao muộn", "dau": "+", "don_gia": 1_000_000, "so_luong": 5, "block_id": "M4:1", "bang_chung": "tiến độ"}]
    r, _ = _tinh(("A", [_hang(1_000_000_000)], {"delta_g": ds}), pp="gia_danh_gia", khoi=KHOI)
    assert r["nha_thau"][0]["delta_g"] == 5_000_000 and len(r["nha_thau"][0]["co"]) == 4
    r, _ = _tinh(("A", [_hang(1_000_000_000)], {"delta_g": ds}))
    assert r["nha_thau"][0]["delta_g"] == 0 and "giá thấp nhất" in r["nha_thau"][0]["co"][0]


@pytest.mark.parametrize("d, nhom", [("29.99", u.KHONG), (30, u.DUOI_50), ("49.99", u.DUOI_50), (50, u.TU_50)])
def test_nguong_30_50(d, nhom):
    assert u.xep_nhom(_hang(1, d))["nhom"] == nhom


def test_cong_thuc_15b_15c_exw():
    assert u.ty_le_trong_nuoc({"gia": "1.080.000", "thue": "80.000", "nhap_ngoai": 600_000}) == 40
    assert u.ty_le_trong_nuoc({"exw": 900, "trong_nuoc": 300}) == Fraction(100, 3)
    with pytest.raises(ValueError):
        u.ty_le_trong_nuoc({"exw": 900, "trong_nuoc": 901})
    with pytest.raises(ValueError):
        u.ty_le_trong_nuoc({"exw": 900})


def test_khong_ke_khai_15a_hoac_khong_phai_hang_viet_nam():
    assert u.xep_nhom(_hang(1, 60, ke_khai_15a=False))["nhom"] == u.KHONG
    assert u.xep_nhom(_hang(1, 60, xuat_xu="Trung Quốc"))["nhom"] == u.KHONG
    x = u.xep_nhom(_hang(1, 60, tai_lieu=False))
    assert x["nhom"] == u.TU_50 and "28.7" in x["co"][0]


def test_moi_nha_thau_nhu_nhau_thi_khong_tinh():
    for d in (None, 40, 60):
        r, x = _tinh(("A", [_hang(100, d)], {}), ("B", [_hang(90, d)], {}))
        assert x == {"A": (0, 100, 2), "B": (0, 90, 1)} and "không tính" in r["can_cu_uu_dai"]


def test_lao_dong_dac_thu():
    _, x = _tinh(("A", [_hang(1000)], {}), ("B", [_hang(1000, 40, lao_dong_dac_thu=True)], {}))
    assert x["A"][0] == 100
    _, x = _tinh(("A", [_hang(1000)], {}), ("B", [_hang(1000, 60, lao_dong_dac_thu=True)], {}),
                 ("C", [_hang(1000, 40, lao_dong_dac_thu=True)], {}))
    assert (x["A"][0], x["C"][0]) == (120, 0)


def test_doi_moi_sang_tao_va_dong_hang():
    r, x = _tinh(("A", [_hang(1000)], {}), ("B", [_hang(1000, 40)], {}), ("C", [_hang(1000, 60)], {}),
                 ("D", [_hang(1050, 60, doi_moi_sang_tao=True)], {}))
    assert [x[k][0] for k in "ABCD"] == [150, 75, 50, 0]
    assert x["C"][2] == x["D"][2] == 1 and "bằng giá so sánh" in r["co"][-1]


def test_nhieu_mat_hang_chi_cong_phan_khong_uu_dai():
    _, x = _tinh(("A", [_hang(600), _hang(400, 40)], {}), ("B", [_hang(1000, 40)], {}))
    assert x["A"][:2] == (45, 1045)


@pytest.mark.skipif(not (law_wiki_dir() / "wiki").is_dir(), reason="chưa init submodule vendor/law-wiki-bidding-v2")
def test_muc_uu_dai_khop_nguyen_van_dieu_6():
    from bid_core.law.corpus import load_kho

    dieu = next(a for a in load_kho().list("nd-214-2025") if a.so == "6")
    for khoan, ty_le in u.TY_LE.values():
        # các mức phải cộng ở điểm a, đúng thứ tự: không ưu đãi, dưới 50%, từ 50%
        muc = re.findall(r"bằng ([\d,]+)%", dieu.khoan[khoan].diem["a"].nguyen_van)
        assert [Fraction(m.replace(",", ".")) for m in muc] == [v for v in ty_le.values() if v]
    for nhom, khoan in ((u.DUOI_50, "1"), (u.TU_50, "2")):
        assert f"hệ số ưu đãi {u.LAO_DONG[nhom]}%" in dieu.khoan[khoan].diem["d"].nguyen_van


def test_chay_doi_chieu_hsmt_va_xuat_excel(tmp_path, monkeypatch):
    muc = "cộng 7,5%; 10%; 2,5%; 12%; 15%; 5%, chi phí từ 50%, D ≥ 30%"
    monkeypatch.setattr("bid_core.extract.phuong_phap.nhan_dien", lambda g: {"tai_chinh": {"gia_tri": "gia_thap_nhat"}})
    goi = lambda m, khac: goi_gia([("WF:1", "Cách tính ưu đãi:"), ("WF:2", m), ("WF:3", f"Các ưu đãi khác: {khac}")])
    f = tmp_path / "p.json"
    f.write_text(json.dumps({"phuong_phap": "gia_thap_nhat", "nha_thau": [
        {"ten": "A", "hang_hoa": [_hang(1000)]}]}), encoding="utf-8")
    monkeypatch.setattr("bid_core.extract.goi.load_goi", lambda d: goi(muc, "Không"))
    r = u.chay(f, tmp_path)
    assert r["loi"] == [] and r["co"] == []
    wb = load_workbook(r["file"])
    assert wb.sheetnames == ["Xep_hang", "Hang_hoa", "Thu_gia", "Luu_y"]
    assert wb["Thu_gia"]["C3"].value == "=ROUND($C$2*(1+B3/100),0)" and wb["Thu_gia"]["B3"].value == 7.5
    monkeypatch.setattr("bid_core.extract.goi.load_goi", lambda d: goi(muc.replace("12%", "13%"), "Nhà thầu nhỏ"))
    r = u.chay(f, tmp_path)
    assert "12%, 13%" in r["co"][0] and "ưu đãi khác" in r["co"][1]
    f.write_text(json.dumps({"phuong_phap": "gia_danh_gia", "nha_thau": []}), encoding="utf-8")
    assert "HSMT dùng" in u.chay(f, tmp_path)["loi"][0]
