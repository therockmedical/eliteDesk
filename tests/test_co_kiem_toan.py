"""Bộ lọc kiểm toán chuyển từ split_ehsmt.py (hạng mục 1.7)."""

from bid_core.extract import co
from tests.goi_gia import goi_gia

BAN_DO = {"mau_04a": {"tu": 95, "den": 95}, "chuong_4_mau_01": {"tu": 77, "den": 81}}


def _goi(bddt="16.500.000", m04="Mẫu số 04A (Scan đính kèm) Chứng nhận bảo hiểm bảo lãnh"):
    khoi = [
        ("WF:35.1", "E-CDNT 10.8", 35), ("WF:35.2", "1. Thư mục chứa file scan Bảo lãnh dự thầu Mẫu số 04A.", 35),
        ("WF:35.3", "E-CDNT 12.1", 35), ("WF:35.4", "Bảo lãnh dự thầu nộp bản gốc", 35),
        ("WF:79.1", "Ngày hoàn thành dịch vụ: Cho đến khi thiết bị đưa vào sử dụng", 79),
        ("WF:81.1", "Mẫu số 01E – Có yêu cầu cụ thể về vật tư, phụ tùng thay thế: Không", 81),
        ("WF:95.1", m04, 95),
        ("CV:1", "- Có bảng báo giá chi tiết các phụ kiện, vật tư thay thế kèm theo."),
        ("CV:2", "- Có bảng báo giá chi phí bảo trì sau thời gian bảo hành."),
        ("CV:3", "Các bên sẽ thương lượng để xem xét điều chỉnh lại giá."),
        ("CV:4", "Nhà thầu phải kiểm định an toàn bức xạ."),
        ("CV:5", "Nhà thầu không có cam kết kiểm định."),
        ("CV:6", "Nhà thầu phải dùng công cụ đánh dấu (highlight) trên catalogue."),
    ]
    summary = {"ban_do_trang": BAN_DO, "phan_lo": [{"code": "PP1", "bid_security_vnd": bddt}]}
    chunks = {"01_e_bdl": ["WF:35.1", "WF:35.2", "WF:35.3", "WF:35.4"],
              "04_chuong_v_yeu_cau_chung": ["CV:1", "CV:2", "CV:3", "CV:4", "CV:5", "CV:6"]}
    return goi_gia(khoi, summary, chunks)


def _theo_loai(ds):
    return {(c["loai_co"], c["block_id"]): c["muc"] for c in ds}


def test_bo_loc_kiem_toan_bddt_nho():
    r = _theo_loai(co._co_kiem_toan(_goi()))
    assert r[("bao_dam_du_thau_mau_thuan", "WF:35.2")] == co.CAN_XEM
    assert ("bao_dam_du_thau_mau_thuan", "WF:35.4") not in r  # ngoài mục 10.8
    assert ("mau_04_thieu_tt134", "WF:95.1") not in r  # BĐDT < 50 triệu: không gắn (đánh giá 16/12/2026)
    assert r[("phu_tung_bao_gia_an", "CV:1")] == co.CAN_XEM
    assert ("phu_tung_bao_gia_an", "CV:2") not in r  # dòng liền kề gộp vào cờ trên
    assert r[("chi_phi_an_tron_goi", "CV:3")] == co.CAN_XEM
    assert r[("chi_phi_an_tron_goi", "CV:4")] == co.THAM_KHAO
    assert ("chi_phi_an_tron_goi", "CV:5") not in r
    assert r[("khac", "CV:6")] == co.THAM_KHAO
    assert r[("tien_do_dich_vu_dinh_tinh", "WF:79.1")] == co.THAM_KHAO


def test_bo_loc_kiem_toan_bddt_lon_va_mau_04a_du():
    r = _theo_loai(co._co_kiem_toan(_goi(bddt="60.000.000")))
    assert not any(k[0] == "bao_dam_du_thau_mau_thuan" for k in r)
    assert r[("mau_04_thieu_tt134", "WF:95.1")] == co.CAN_XEM
    du = "Mẫu số 04A Chứng nhận bảo hiểm bảo lãnh ... 5. từ chối thương thảo hợp đồng"
    r = _theo_loai(co._co_kiem_toan(_goi(m04=du)))
    assert not any(k[0] == "mau_04_thieu_tt134" for k in r)


def test_bddt_goi_mot_phan_doc_tu_ebdl():
    g = goi_gia([("WF:38.1", "Giá trị bảo đảm dự thầu: 13.200.000 VND Đối với nhà thầu...")],
                {"phan_lo": []}, {"01_e_bdl": ["WF:38.1"]})
    assert co._gia_tri_bddt(g) == [13_200_000]


def test_giay_phep_ban_hang_phu_dinh():
    """Đánh giá phản xét 16/12/2026: câu "Không yêu cầu giấy phép bán hàng" không phải yêu cầu."""
    assert co._GPBH_PHU_DINH.search("Không yêu cầu nhà thầu nộp giấy phép bán hàng của nhà sản xuất")
    assert co._GPBH_PHU_DINH.search("Giấy phép bán hàng: Không")
    assert not co._GPBH_PHU_DINH.search("Nhà thầu phải nộp giấy phép bán hàng của nhà sản xuất")


def test_nhan_hieu_tuong_thich():
    """Tên hãng chỉ để mô tả tương thích không phải chỉ định nhãn hiệu (người dùng chốt 16/12/2026)."""
    assert co._TUONG_THICH.search("Giấy in nhiệt dùng trong các máy in Sony, Mitsubishi và Toshiba")
    assert co._TUONG_THICH.search("Đầu dò tương thích với máy Philips")
    # câu thật của IB2600617857 CV:7.25, CV:10.10
    assert co._TUONG_THICH.search("Có thể sử dụng phổ biến trong tất cả các dòng máy in Sony, Mitsubishi và Toshiba")
    assert co._TUONG_THICH.search("Phim tương thích máy in phim khô laser Konica")
    assert not co._TUONG_THICH.search("Máy in Sony UP-D898MD")
