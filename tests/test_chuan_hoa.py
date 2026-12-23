"""Chuẩn hóa thông số, đơn vị (1.6) và ranh giới mặt hàng Chương V PDF."""

import pytest

from bid_core.extract.chuan_hoa import chuan_hoa, doc_so, hien_thi, quy_doi
from bid_core.extract.mat_hang import danh_muc_pham_vi, gan_mat_hang, ranh_gioi
from tests.goi_gia import goi_gia


@pytest.mark.parametrize("s,v", [("2.500", 2500), ("5,5", 5.5), ("1.5", 1.5), ("0.025", 0.025),
                                 ("1.234.567,8", 1234567.8), ("-10", -10), ("01", 1),
                                 ("50,000", 50000), ("0,125", 0.125), ("2,500", 2.5)])
def test_doc_so_kieu_viet_nam(s, v):
    assert doc_so(s) == v


@pytest.mark.parametrize("tt,gt,dv,mn,mx", [("=", "1315 ±≤2%", "mm", 1315, 1315), ("bao_phu", "520 ~ 810 ±10", "mm", 520, 810),
                                         ("=", "220 +/- 10%", "V", 220, 220), ("bao_phu", "-10 ~ +50", "°C", -10, 50)])
def test_sai_so_cho_phep_khong_phai_nguong(tt, gt, dv, mn, mx):
    """Golden IB2600602040 CV:566, CV:938: ±% là sai số (người dùng chốt 11/12/2026), không làm hỏng ngưỡng."""
    c = chuan_hoa(tt, gt, dv)
    assert (c["trang_thai"], c["min"], c["max"]) == ("so", mn, mx)
    assert ("sai số" in " ".join(c["ghi_chu"])) == ("±" in gt or "+/-" in gt)


@pytest.mark.parametrize("a,b,dv", [("60 000", "60000", "Lux"), ("140 x 180", "140x180", "cm"),
                                    ("(1500 × 1500)", "1500x1500", None)])
def test_khoang_trang_phan_nghin_va_dau_x(a, b, dv):
    """IB2600467487 CV:253, CV:109, CV:164: cùng giá trị, chỉ khác khoảng trắng/dấu x."""
    ca, cb = chuan_hoa("=", a, dv), chuan_hoa("=", b, dv)
    assert ca["trang_thai"] == cb["trang_thai"] != "khong_doc_duoc"
    assert (ca["min"], ca["max"], ca["danh_sach"]) == (cb["min"], cb["max"], cb["danh_sach"])


def test_so_song_khong_phai_chieu_dai():
    """Lệch golden IB2600579327 CV:76: '2,0 cm-1' bị đọc thành 20 mm."""
    c = chuan_hoa("<=", "2,0 cm-1", None)
    assert (c["max"], c["don_vi"], c["dai_luong"]) == (2, "cm-1", "so_song")


def test_gio_phut_bang_so_thap_phan():
    """Lệch golden IB2600622367 CV:76: '5 giờ 30 phút' và '5,5' giờ phải ra cùng giá trị."""
    a = chuan_hoa(">=", "5 giờ 30 phút", "giờ")
    b = chuan_hoa(">=", "5,5", "giờ")
    assert a["trang_thai"] == b["trang_thai"] == "so"
    assert (a["min"], a["don_vi"]) == (b["min"], b["don_vi"]) == (5.5, "h")
    assert quy_doi("330 phút") == quy_doi("5,5 h") == (5.5, "h")


@pytest.mark.parametrize("tt,gt,dv,mn,mx,don_vi", [
    (">=", "12", "tháng", 12, None, "tháng"),
    (">=", "1 năm", None, 12, None, "tháng"),
    ("<=", "≤ 140µm", None, None, 0.14, "mm"),
    (">=", "2.500", "mAs", 2500, None, "mAs"),
    (">=", "30", "độ C", 30, None, "°C"),
    (">=", "30", "ºC", 30, None, "°C"),
    (">=", "270", "mmHg", 270, None, "mmHg"),
    (">=", "1TB", None, 1000, None, "GB"),
    ("<=", "150", "ngày", None, 3600, "h"),
    ("bao_phu", "≤ 40 đến ≥110", "kV", 40000, 110000, "V"),
    ("bao_phu", "Từ ≤ 1mAs đến ≥ 100", "mAs", 1, 100, "mAs"),
    ("trong_khoang", "-10 đến 40", "°C", -10, 40, "°C"),
    (">=", "01", "cái", 1, None, "cái"),
])
def test_so_va_don_vi(tt, gt, dv, mn, mx, don_vi):
    c = chuan_hoa(tt, gt, dv)
    assert c["trang_thai"] == "so", c
    assert (c["min"], c["max"], c["don_vi"]) == (mn, mx, don_vi)


def test_dai_do_doi_sang_bao_phu():
    c = chuan_hoa("trong_khoang", "0-100", "%", "Dải đo SpO2")
    assert (c["toan_tu"], c["min"], c["max"]) == ("bao_phu", 0, 100) and c["ghi_chu"]
    assert chuan_hoa("trong_khoang", "10-40", "°C", "Nhiệt độ hoạt động")["toan_tu"] == "trong_khoang"


def test_danh_sach_kich_thuoc_chu():
    assert chuan_hoa("co", "25, 50", "mm/giây")["danh_sach"] == [25, 50]
    k = chuan_hoa(">=", "14 x 17", "inch")
    assert k["trang_thai"] == "kich_thuoc" and k["danh_sach"] == [355.6, 431.8]
    c = chuan_hoa("=", "CsI hoặc tương đương", None)
    assert c["trang_thai"] == "chu" and c["danh_sach"] == ["CsI"] and "tương đương" in c["ghi_chu"][0]
    assert chuan_hoa("thuoc_danh_sach", "Halogen hoặc LED", None)["danh_sach"] == ["Halogen", "LED"]
    assert chuan_hoa("co", "Có chức năng in báo cáo", None)["trang_thai"] == "tinh_nang"


def test_mot_dong_hai_thong_so_va_hai_nguong_hoac():
    assert chuan_hoa("=", "220V, 50Hz", None)["trang_thai"] == "can_tach"
    assert chuan_hoa("=", "220", "V, Hz")["trang_thai"] == "can_tach"
    h = chuan_hoa("<=", "± ≤ 2 nhịp/phút hoặc ≤ 1%", None)
    assert h["trang_thai"] == "hoac" and len(h["danh_sach"]) == 2


def test_khong_doan_don_vi_la_va_so_dinh_chu():
    c = chuan_hoa(">=", "9", "góc kép")
    assert c["trang_thai"] == "khong_ro_don_vi" and c["min"] == 9
    assert chuan_hoa("thuoc_danh_sach", "các nước thuộc nhóm G7", None)["trang_thai"] == "chu"  # 7 trong G7
    assert chuan_hoa("=", "27G, 30G", None)["don_vi"] is None  # cỡ kim, không phải gam
    assert chuan_hoa(">=", "abc", None)["trang_thai"] == "khong_doc_duoc"


def test_hien_thi():
    assert hien_thi(chuan_hoa(">=", "5 giờ 30 phút", None)) == "≥ 5.5 h"
    assert hien_thi(chuan_hoa("bao_phu", "0-100", "%")) == "0–100 % (phủ cả dải)"


# ---------------------------------------------------------------- ranh giới mặt hàng Chương V PDF

_SUMMARY = {"ban_do_trang": {"chuong_4_mau_01": {"tu": 70, "den": 71}}}
_PHAM_VI = [
    ("WF:70.3", "STT Danh mục hàng hóa(1) Đơn vị tính Khối lượng 1 Kim nha khoa Cái 600 Theo quy định tại", 70),
    ("WF:70.4", ("Chương V Bệnh viện 12 tháng (Giao hàng nhiều lần) 2 Chổi đánh bóng dùng trong nha khoa Cái 720 "
                "Theo quy định tại"), 70),
    ("WF:71.1", "Chương V Bệnh viện 12 tháng (Giao hàng nhiều lần) 3 Kéo chuôi vàng phẫu thuật Cái 5 Theo quy định tại",
     71),
]
_CV = [
    ("CV:4.10", "STT Danh mục hàng hóa Yêu cầu về cấu hình 1 Kim nha khoa", 4),
    ("CV:4.13", "- Kích cỡ kim 27G, 30G", 4),
    ("CV:4.18", "100 cái/hộp 2 Chổi đánh bóng dùng trong nha khoa Chổi đánh bóng nha khoa hay còn gọi là chổi cước", 4),
    ("CV:5.1", "- Giúp đánh bóng sạch kẽ răng", 5),
    ("CV:5.2", "Hộp 144 cái 3 Kéo phẫu thuật - Kéo thẳng", 5),  # tên ở Chương V khác Biểu phạm vi sau từ đầu
    ("CV:5.3", "- Chất liệu thép không gỉ", 5),
]


def test_danh_muc_pham_vi_bo_stt_cua_tien_do():
    dm = danh_muc_pham_vi(goi_gia(_PHAM_VI, _SUMMARY))
    assert [d["ten"] for d in dm] == ["Kim nha khoa", "Chổi đánh bóng dùng trong nha khoa", "Kéo chuôi vàng phẫu thuật"]


def test_ranh_gioi_va_gan_mat_hang():
    g = goi_gia(_PHAM_VI + _CV, _SUMMARY)
    rg = ranh_gioi(g)
    assert [(r["stt"], r["block_dau"], r["block_cuoi"]) for r in rg] == [
        (1, "CV:4.10", "CV:4.18"), (2, "CV:4.18", "CV:5.2"), (3, "CV:5.2", "CV:5.3")]
    assert gan_mat_hang(g, rg, "CV:4.13", "Kích cỡ kim")["stt"] == 1
    assert gan_mat_hang(g, rg, "CV:4.18", "100 cái/hộp")["stt"] == 1  # đuôi mặt hàng 1
    assert gan_mat_hang(g, rg, "CV:4.18", "Chổi đánh bóng nha khoa hay")["stt"] == 2
    assert gan_mat_hang(g, rg, "CV:5.3", "Chất liệu")["stt"] == 3


def test_ranh_gioi_bo_qua_docx():
    g = goi_gia(_PHAM_VI + [(b, t) for b, t, _ in _CV], _SUMMARY)
    assert ranh_gioi(g) == []


def test_don_vi_vat_tu_tieu_hao():
    """Đơn vị của bảng vật tư (IB2600617857): % (w/w), g/g, g/m2, MPa, N, mmol/L, mg/dm2."""
    assert chuan_hoa("=", "10", "% (w/w)")["don_vi"] == "%"
    assert chuan_hoa(">=", "5", "g/g")["trang_thai"] == "so"
    c = chuan_hoa("trong_khoang", "400-420", "g/m2")
    assert (c["min"], c["max"], c["don_vi"]) == (400, 420, "g/m2")
    assert chuan_hoa(">=", "600", "VPN")["don_vi"] == "HV"
    assert chuan_hoa(">=", "12,5", "N")["min"] == 12.5
    assert chuan_hoa("bao_phu", "1.1 - 33.3", "mmol/L")["max"] == 33.3
    assert chuan_hoa("<=", "3", "ngày làm việc")["trang_thai"] == "so"


def test_mat_hang_cuoi_dung_truoc_muc_yeu_cau_khac():
    """Mặt hàng cuối không ôm mục "1.3. Các yêu cầu khác" dù chunk TSKT kéo tới đó (IB2600617857)."""
    cv = _CV + [("CV:5.4", "1.3. Các yêu cầu khác", 5), ("CV:5.5", "* Nhà thầu phải nộp cùng với E-HSDT", 5)]
    g = goi_gia(_PHAM_VI + cv, _SUMMARY, {"05_chuong_v_tskt": [b for b, _, _ in cv]})
    rg = ranh_gioi(g)
    assert rg[-1]["block_cuoi"] == "CV:5.3"
    assert gan_mat_hang(g, rg, "CV:5.5", "Nhà thầu phải nộp") is None


# Gói nhiều phần (IB2600613384): Mẫu 01A có cột mã phần (bị ngắt "PP2600497 363"), tên phần lô = danh mục hàng hóa;
# Chương V PDF chèn khoảng trắng giữa chữ ("Đ èn m ổ").
_SUMMARY_PHAN = {"ban_do_trang": {"chuong_4_mau_01": {"tu": 88, "den": 89}}}
_PHAM_VI_PHAN = [
    ("WF:88.1", ("STT Mã phần lô Tên phần lô Danh mục hàng hóa(1) Đơn vị tính Khối lượng 1 PP2600497 363 Phần 1. "
                 "MÁY XQUANG KỸ THUẬT SỐ Phần 1. MÁY XQUANG KỸ THUẬT SỐ Bộ 1 Theo quy định tại Chương V. Bệnh viện "
                 "90 ngày STT Mã phần lô Hóa 2 PP2600497 364 Phần 2. Máy đo độ loãng xương toàn thân Phần 2. Máy đo "
                 "độ loãng xương toàn thân Máy 1 Theo quy định tại Chương V."), 88),
    ("WF:89.1", ("Bệnh viện 90 ngày 3 PP2600497 370 Phần 3. Hệ thống nội soi tai mũi họng Phần 3. Hệ thống nội soi "
                 "tai mũi họng Hệ thống 1 Theo quy định tại Chương V."), 89),
]
_CV_PHAN = [
    ("CV:3.1", "1", 3),  # STT và tên ở khối riêng
    ("CV:3.2", "MÁY X", 3),
    ("CV:3.4", "QUANG K", 3),
    ("CV:3.9", "- Hàng hóa m ới 100%", 3),
    ("CV:6.35", "K ết n ối His/Pac 2 Máy đo đ ộ loãng xương toàn thân", 6),
    ("CV:6.36", "- Đo toàn thân", 6),
    ("CV:11.1", "3 H ệ thống nội soi tai mũi họng", 11),
    ("CV:11.2", "- Nguồn sáng LED", 11),
    ("CV:11.13", "* Ghi chú: Nhà thầu dự thầu hàng hóa theo yêu cầu có đặc tính thông số kỹ thuật quy định", 11),
    ("CV:12.2", "BIỂU MẪU DỰ THẦU VỀ MẶT KỸ THUẬT", 12),
]


def test_danh_muc_pham_vi_goi_nhieu_phan():
    dm = danh_muc_pham_vi(goi_gia(_PHAM_VI_PHAN, _SUMMARY_PHAN))
    assert [d["ten"] for d in dm] == [
        "Phần 1. MÁY XQUANG KỸ THUẬT SỐ", "Phần 2. Máy đo độ loãng xương toàn thân",
        "Phần 3. Hệ thống nội soi tai mũi họng"]


def test_ranh_gioi_goi_nhieu_phan_chu_bi_chen_khoang_trang():
    g = goi_gia(_PHAM_VI_PHAN + _CV_PHAN, _SUMMARY_PHAN, {"05_chuong_v_tskt": [b for b, _, _ in _CV_PHAN]})
    rg = ranh_gioi(g)
    assert [(r["stt"], r["block_dau"], r["block_cuoi"]) for r in rg] == [
        (1, "CV:3.1", "CV:6.35"), (2, "CV:6.35", "CV:6.36"), (3, "CV:11.1", "CV:11.2")]
    assert rg[1]["giua_khoi"] and not rg[0]["giua_khoi"]
    assert gan_mat_hang(g, rg, "CV:3.4", "QUANG K")["stt"] == 1
    assert gan_mat_hang(g, rg, "CV:11.2", "Nguồn sáng")["ten"] == "Phần 3. Hệ thống nội soi tai mũi họng"
    assert gan_mat_hang(g, rg, "CV:12.2", "BIỂU MẪU DỰ THẦU") is None  # mặt hàng cuối dừng trước ghi chú sau bảng


def test_don_vi_G_la_co_kim():
    """Đơn vị "G" (cỡ kim) không phải gam; golden 617857 CV:4.13 ghi co "27G, 30G" đơn vị G."""
    from bid_core.extract.chuan_hoa import chuan_hoa

    c = chuan_hoa("co", "27G, 30G", "G", "Cỡ kim")
    assert c["danh_sach"] == [27, 30] and c["dai_luong"] == "dem"
    assert chuan_hoa("co", "500", "g", "Khối lượng")["dai_luong"] == "khoi_luong"


def test_nhiet_do_ghi_do_la_do_c():
    ten = "Nhiệt độ hoạt động tối đa"
    c = chuan_hoa(">=", "30", "độ C", ten)
    assert chuan_hoa(">=", "30", "độ", ten) == c
    assert chuan_hoa(">=", "30 độ", None, ten) == c
    assert chuan_hoa(">=", "30 độ C", None, ten)["don_vi"] == "°C"
    assert chuan_hoa(">=", "30", "độ", "Góc quay")["don_vi"] == "độ"
