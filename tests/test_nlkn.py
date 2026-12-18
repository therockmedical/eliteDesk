"""1.9 + 1.10: nhập bảng kê năng lực (mẫu TT 79) và tự kiểm Bảng số 01 với ngưỡng đọc từ HSMT."""

import shutil
from pathlib import Path

import pytest
from openpyxl import load_workbook

from bid_core.db import connect
from bid_core.doi_chieu import hien_hanh as dc_hien_hanh
from bid_core.extract.goi import GoiDaParse, Khoi
from bid_core.extract.nguong_nlkn import doc_nguong
from bid_core.nang_luc import hien_hanh, nhap
from bid_core.rules_nlkn import danh_gia

MAU = Path(__file__).resolve().parents[1] / "references" / "mau-bang-ke-nang-luc-tt79-4a.xlsx"

KHOI_1 = [  # nguyên văn webform Bảng số 01 (rút từ IB2600622133)
    ("(Đối với nhà thầu không phải là nhà sản xuất(1) ra hàng hóa thuộc phạm vi của gói thầu) ... 1 Lịch sử không "
    "hoàn thành hợp đồng do lỗi của nhà thầu Từ ngày 01 tháng 01 năm 2023(2) đến thời điểm đóng thầu, nhà thầu "
    "không có từ 02 hợp đồng trở lên (cung cấp hàng hóa, EPC, EP, PC, chìa khóa trao tay) không hoàn thành"),
    ("Mẫu số 08 3.2 Doanh thu bình quân hằng năm Doanh thu bình quân hằng năm (không bao gồm thuế VAT) của 3 (6) "
    "năm tài chính gần"),
    "(không bao gồm thuế VAT) nhất so với thời điểm đóng thầu của nhà thầu có giá trị tối thiểu là 1.257.142.857(7) VND.",
    ("4 Kinh nghiệm thực hiện hợp đồng cung cấp hàng hoá tương tự Nhà thầu đã hoàn thành tối thiểu 01 hợp đồng "
    "tương tự với tư cách là nhà thầu chính ... trong khoảng thời gian kể từ ngày 01 tháng 01 năm 2021(9) đến thời "
    "điểm đóng thầu."),
    "- Có tính chất tương tự: Hợp đồng cung cấp thiết bị y tế có mã HS 9022 hoặc HS 9018(10)",
    "- Có quy mô (giá trị) tối thiểu: 440.000.000 VND.(11) Trường hợp gói thầu có nhiều loại hàng hóa",
    "(Đối với nhà thầu là nhà sản xuất(1) ...) Từ ngày 01 tháng 01 năm 2019(2) ... không có từ 05 hợp đồng trở lên",
]
KHOI_X = [  # gói nhiều phần: Bảng 01 dẫn sang Bảng X (rút từ IB2600622367, số bị chèn khoảng trắng)
    KHOI_1[0], KHOI_1[1],
    "(không bao gồm thuế VAT) nhất so với thời điểm đóng thầu của nhà thầu có giá trị tối thiểu quy định tại bảng X",
    KHOI_1[3], "- Có quy mô (giá trị) tối thiểu quy định tại bảng X (11)", KHOI_1[6],
    ("STT Mã phần (lô) Tên phần (lô) ... 1 PP2600507468 Phần 1: Máy Xquang di động 1.100.000.00 0 1.571.428.57 1 "
    "Thiết bị y tế 550.000.000 - Công suất thiết kế"),
    "2 PP2600507469 Phần 2: Monitor theo dõi bệnh nhân 5 thông số 297.000.000 424.285.714 Thiết bị y tế 148.500.000",
]


@pytest.mark.parametrize("khoi, gia_tri, block", [  # nguyên văn 4 gói thật (18/12/2026)
    (["- Có quy mô (giá trị) tối thiểu: 1.606.800.000 đồng.(11) Trường hợp gói thầu"], 1_606_800_000, "WF:1.1"),
    (["- Có quy mô (giá trị) tối thiểu: 1.869.000.000 VNĐ .(11) Trường hợp gói thầu"], 1_869_000_000, "WF:1.1"),
    (["- Có quy mô (giá trị) tối thiểu:", "24.750.000.000 VND .(11) Trường hợp gói thầu"], 24_750_000_000, "WF:2.1"),
    (["- Có quy mô (giá trị) tối thiểu:", "1.477.250.000 .(11) Trường hợp gói thầu"], 1_477_250_000, "WF:2.1"),
])
def test_quy_mo_cac_kieu_viet(khoi, gia_tri, block):
    ng = doc_nguong(_goi([KHOI_1[0], *khoi, KHOI_1[6]]))
    q = ng["quy_mo"]
    assert q["gia_tri"] == gia_tri and q["block_id"] == block  # khối đầu là KHOI_1[0]


def _goi(van_ban: list[str]) -> GoiDaParse:
    khoi = {f"WF:{i}.1": Khoi(f"WF:{i}.1", "wf", "HSMT.pdf", t) for i, t in enumerate(van_ban)}
    return GoiDaParse(Path("."), {"meta": {"ma_tbmt": "IB0000000001"}}, khoi, {}, {},
                      {"02_nang_luc_kinh_nghiem": list(khoi)})


def _bang_ke(tmp_path: Path, doanh_thu=(1.0e9, 1.5e9, 1.4e9), hd_gia=500_000_000, khai="Không có") -> Path:
    p = tmp_path / "bang_ke.xlsx"
    shutil.copy(MAU, p)
    wb = load_workbook(p)
    ws = wb["05A_HD_tuong_tu"]
    for c, v in zip("ABCDEFHVU", [1, "HĐ 01/2024 máy X-quang", "10/01/2024", "30/06/2024", hd_gia, None,
                                  "Nhà thầu chính độc lập", "Có", "HĐ, BB nghiệm thu"]):
        ws[f"{c}7"] = v
    for c, v in zip("ABCDEF", [2, "HĐ 02/2020 cũ", "01/01/2020", "01/06/2020", 900_000_000, None]):
        ws[f"{c}8"] = v
    wb["07_HD_khong_HT"]["C4"] = khai
    ws = wb["08_Tai_chinh"]
    for c, nam, dt in zip("BCD", (2023, 2024, 2025), doanh_thu):
        ws[f"{c}6"], ws[f"{c}7"], ws[f"{c}8"], ws[f"{c}10"] = nam, 5e9, 3e9, dt
    wb.save(p)
    return p


def test_doc_nguong_bang_01_va_bang_x():
    ng = doc_nguong(_goi(KHOI_1))
    assert ng["khong_hoan_thanh"]["tu_nam"] == 2023 and ng["khong_hoan_thanh"]["toi_da_duoi"] == 2
    assert [ng[k]["gia_tri"] for k in ("so_nam_doanh_thu", "doanh_thu", "so_hop_dong", "hop_dong_tu_nam", "quy_mo")] \
        == [3, 1_257_142_857, 1, 2021, 440_000_000]
    assert ng["doanh_thu"]["block_id"] == "WF:2.1" and "1.257.142.857" in ng["doanh_thu"]["quote"]
    assert not ng["dung_bang_x"]
    ngx = doc_nguong(_goi(KHOI_X))
    assert ngx["dung_bang_x"] and ngx["doanh_thu"] is None
    assert {p: (v["doanh_thu"]["gia_tri"], v["quy_mo"]["gia_tri"]) for p, v in ngx["theo_phan"].items()} == {
        "PP2600507468": (1_571_428_571, 550_000_000), "PP2600507469": (424_285_714, 148_500_000)}


def test_nhap_bang_ke_va_danh_gia(tmp_path):
    conn = connect(tmp_path / "bid.sqlite3")
    r = nhap(conn, _bang_ke(tmp_path))
    assert (r["so_hop_dong"], r["so_nam_tai_chinh"]) == (2, 3)  # bỏ dòng ví dụ VD
    assert nhap(conn, tmp_path / "bang_ke.xlsx")["da_co"]
    kho = hien_hanh(conn)
    kq = {k["tieu_chi"]: k["ket_qua"] for k in danh_gia(doc_nguong(_goi(KHOI_1)), kho)}
    assert kq == {"1": "dat", "2": "can_xem", "3.1": "dat", "3.2": "dat", "4": "dat", "5": "can_xem"}
    # HĐ hoàn thành sau ngày phát hành E-HSMT: không tự tính đạt, để người kiểm với thời điểm đóng thầu
    hd = {k["tieu_chi"]: k for k in danh_gia(doc_nguong(_goi(KHOI_1)), kho, ngay_moc="2020-01-01")}["4"]
    assert hd["ket_qua"] == "can_xem" and "sau ngày phát hành E-HSMT" in hd["chi_tiet"]
    conn.close()


def test_khong_dat_va_thieu_du_lieu(tmp_path):
    conn = connect(tmp_path / "bid.sqlite3")
    nhap(conn, _bang_ke(tmp_path, doanh_thu=(1.0e9, 1.1e9, 1.2e9), hd_gia=400_000_000, khai=None))
    kq = {k["tieu_chi"]: k for k in danh_gia(doc_nguong(_goi(KHOI_1)), hien_hanh(conn))}
    assert kq["1"]["ket_qua"] == "thieu_du_lieu"  # Mẫu 07 chưa chọn kê khai
    assert kq["3.2"]["ket_qua"] == "khong_dat"  # bình quân 1,1 tỷ < 1,257 tỷ
    assert kq["4"]["ket_qua"] == "khong_dat"  # HĐ 2024 400 triệu < 440 triệu; HĐ 2020 quá hạn
    ngx = doc_nguong(_goi(KHOI_X))
    kqx = {k["tieu_chi"]: k["ket_qua"] for k in danh_gia(ngx, hien_hanh(conn))}
    assert kqx["3.2"] == "thieu_du_lieu" and kqx["4"] == "thieu_du_lieu"  # chưa chọn phần
    kqx = {k["tieu_chi"]: k["ket_qua"] for k in danh_gia(ngx, hien_hanh(conn), ["PP2600507469"])}
    assert kqx["3.2"] == "dat" and kqx["4:PP2600507469"] == "dat"
    kqx = {k["tieu_chi"]: k["ket_qua"] for k in danh_gia(ngx, hien_hanh(conn), ["PP2600507468", "PP2600507469"])}
    assert kqx["3.2"] == "khong_dat"  # dự 2 phần: doanh thu cộng dồn 1,996 tỷ
    assert kqx["4:PP2600507468"] == "khong_dat" and kqx["4:PP2600507469"] == "dat"  # từng phần, không cộng
    conn.close()


def test_ghi_nhat_ky_va_kiem_lai(tmp_path, monkeypatch):
    from bid_core import doi_chieu, rules_nlkn
    from bid_core.extract import goi as goi_mod

    monkeypatch.setattr(goi_mod, "load_goi", lambda _: _goi(KHOI_1))
    conn = connect(tmp_path / "bid.sqlite3")
    bk = _bang_ke(tmp_path)
    nhap(conn, bk)
    r = rules_nlkn.chay(tmp_path, conn, ghi_nhat_ky=True)
    assert r["tong_hop"] == {"dat": 4, "can_xem": 2}
    kl = {k["tieu_chi"]: k for k in dc_hien_hanh(conn, "IB0000000001")}
    assert kl["nlkn:3.2"]["trang_thai_bang_chung"] == "chua_du"  # bảng kê là tài liệu tự soạn
    assert kl["nlkn:3.2"]["yeu_cau"]["nguon"][0]["block_id"] == "WF:2.1"
    bk.write_bytes(bk.read_bytes() + b"x")
    assert len(doi_chieu.kiem_lai(conn, "IB0000000001", tmp_path)["can_kiem_lai_moi"]) == 6
    conn.close()


def test_thieu_nam_va_chua_ke_hop_dong(tmp_path):
    conn = connect(tmp_path / "bid.sqlite3")
    p = _bang_ke(tmp_path)
    wb = load_workbook(p)
    for r in (7, 8):
        for c in "ABCDE":
            wb["05A_HD_tuong_tu"][f"{c}{r}"] = None
    wb["08_Tai_chinh"]["B6"] = None  # còn 2/3 năm doanh thu
    wb.save(p)
    nhap(conn, p)
    kq = {k["tieu_chi"]: k["ket_qua"] for k in danh_gia(doc_nguong(_goi(KHOI_1)), hien_hanh(conn))}
    assert kq["3.2"] == "thieu_du_lieu" and kq["4"] == "thieu_du_lieu"
    conn.close()


@pytest.mark.parametrize("v,ky_vong", [("40%", 0.4), (40, 0.4), (0.4, 0.4), (None, None)])
def test_ty_le(v, ky_vong):
    from bid_core.nang_luc import _ty_le

    assert _ty_le(v) == ky_vong
