"""Test tái hiện các lỗi nêu trong bản review 24/12/2026 (project-docs/review-elitedesk.md trên máy người dùng)."""

import json

import pytest

from bid_core.extract.chuan_hoa import chuan_hoa
from bid_core.so_sanh import so_sanh

# ---------------------------------------------------------------- năng lực


@pytest.mark.parametrize("v, ky_vong", [("40,5%", 0.405), ("0,4", 0.4), ("0.1234", 0.1234), ("0,5%", 0.005),
                                        ("100%", 1), (0, 0), ("0%", 0)])
def test_ty_le_so_thap_phan_viet(v, ky_vong):
    from bid_core.nang_luc import _ty_le

    assert _ty_le(v) == pytest.approx(ky_vong)


@pytest.mark.parametrize("v, ky_vong", [("1.234.567 VND", 1234567), ("26,500", 26500), ("26.500", 26500),
                                        ("500,000,000", 5e8), ("1234,5", 1234.5), (12.5, 12.5), ("-", None)])
def test_so_tien(v, ky_vong):
    from bid_core.nang_luc import _so

    assert _so(v) == ky_vong


@pytest.mark.parametrize("v, ky_vong", [("15/06/2026 09:00", "2026-06-15"), ("2026-06-15", "2026-06-15"),
                                        ("2026-06-15T09:00", "2026-06-15"), ("5/6/2026", "2026-06-05"), ("", None)])
def test_ngay_phat_hanh_kem_gio_hoac_iso(v, ky_vong):
    from bid_core.nang_luc import _ngay

    assert _ngay(v) == ky_vong


def test_bang_ke_lien_danh_0_va_nhieu_hd_khong_hoan_thanh(tmp_path):
    from openpyxl import load_workbook
    from test_nlkn import MAU

    from bid_core.nang_luc import doc_bang_ke

    wb = load_workbook(MAU)
    ws = wb["05A_HD_tuong_tu"]
    ws["B7"], ws["E7"], ws["J7"] = "HĐ A", 1000, 0
    ws["B8"], ws["E8"], ws["J8"] = "HĐ B", 1000, "40,5%"
    ws["B9"], ws["E9"] = "HĐ C", 1000
    ws = wb["07_HD_khong_HT"]
    for r in range(6, 12):  # 6 hợp đồng, mẫu chỉ kẻ sẵn 5 dòng
        ws[f"B{r}"], ws[f"D{r}"] = "Năm 2024", f"HĐ {r}"
    p = tmp_path / "bk.xlsx"
    wb.save(p)
    bk = doc_bang_ke(p)
    assert [h["gia_tri_xet"] for h in bk["hop_dong"]] == [0, pytest.approx(405), 1000]
    assert [h["nam"] for h in bk["hd_khong_ht"]] == [2024] * 6


@pytest.mark.parametrize("khai, nam, toi_da, ky_vong", [
    ("Không có", [], 2, "dat"),
    ("Không có hoặc có 01 HĐ", [None], 2, "dat"),  # tính cả dòng thiếu năm vẫn dưới ngưỡng
    ("Không có hoặc có 01 HĐ", [None, 2024], 2, "thieu_du_lieu"),
    ("CÓ TỪ 02 HĐ trở lên", [], 2, "khong_dat"),
    ("Có từ 02 HĐ trở lên", [2024, 2025], 5, "dat"),  # ngưỡng nhà sản xuất là 05
    ("Có từ 02 HĐ trở lên", [], 5, "thieu_du_lieu"),  # khai có mà không kê dòng nào
    ("Có từ 05 HĐ trở lên", [], 5, "khong_dat"),
])
def test_hd_khong_hoan_thanh(khai, nam, toi_da, ky_vong):
    from bid_core.rules_nlkn import _khong_ht

    kho = {"hd_khong_ht_khai": khai, "hd_khong_ht": [{"nam": n, "mo_ta": "x"} for n in nam]}
    assert _khong_ht({"khong_hoan_thanh": {"tu_nam": 2023, "toi_da_duoi": toi_da}}, kho)["ket_qua"] == ky_vong


def test_phan_ghi_trung_khong_cong_nguong_hai_lan():
    from test_nlkn import KHOI_X, _goi

    from bid_core.extract.nguong_nlkn import doc_nguong
    from bid_core.rules_nlkn import danh_gia

    kho = {"hop_dong": [], "hd_khong_ht": [], "hd_khong_ht_khai": "Không có",
           "tai_chinh": [{"nam": n, "doanh_thu": 5e8} for n in (2023, 2024, 2025)]}
    kq = danh_gia(doc_nguong(_goi(KHOI_X)), kho, ["PP2600507469", "PP2600507469"])
    assert [k["ket_qua"] for k in kq if k["tieu_chi"] == "3.2"] == ["dat"]
    assert sum(k["tieu_chi"] == "4:PP2600507469" for k in kq) == 1


def test_nlkn_ghi_duong_dan_tuong_doi_voi_data(tmp_path, monkeypatch):
    from test_nlkn import KHOI_1, _bang_ke, _goi

    from bid_core import doi_chieu, nang_luc, rules_nlkn
    from bid_core.db import connect
    from bid_core.extract import goi as goi_mod

    data = tmp_path / "data"
    (data / "nang-luc").mkdir(parents=True)
    monkeypatch.setenv("BID_DATA_DIR", str(data))
    monkeypatch.setattr(goi_mod, "load_goi", lambda _: _goi(KHOI_1))
    conn = connect()
    nang_luc.nhap(conn, _bang_ke(data / "nang-luc"))
    rules_nlkn.chay(tmp_path, conn, ghi_nhat_ky=True)
    assert doi_chieu.hien_hanh(conn, "IB0000000001")[0]["bang_chung"][0]["file"] == "nang-luc/bang_ke.xlsx"
    assert doi_chieu.kiem_lai(conn, "IB0000000001", data)["can_kiem_lai_moi"] == []
    conn.close()


# ---------------------------------------------------------------- chuẩn hóa và so thông số


@pytest.mark.parametrize("gt, lo, hi, dv", [
    ("40kV-110kV", 40000, 110000, "V"), ("10%-90%", 10, 90, "%"), ("0°C-40°C", 0, 40, "°C"),
    ("-20°C - -10°C", -20, -10, "°C"), ("-20 đến 40°C", -20, 40, "°C"),
    ("365 ngày đến 24 tháng", 12, 24, "tháng"),
])
def test_khoang_co_don_vi_dinh_lien(gt, lo, hi, dv):
    c = chuan_hoa("trong_khoang", gt, None)
    assert (c["trang_thai"], c["min"], c["max"], c["don_vi"]) == ("so", lo, hi, dv)


def test_tron_ngay_voi_thang_khong_doan():
    c = chuan_hoa("trong_khoang", "30 ngày đến 12 tháng", None)
    assert c["trang_thai"] == "khong_doc_duoc" and c["max"] is None


def _ss(tt, gt, dv, chao, dv_chao=None):
    return so_sanh({"tham_so": "x", "toan_tu": tt, "gia_tri": gt, "don_vi": dv, "dieu_kien_do": None},
                   {"gia_tri": chao, "don_vi": dv_chao})["ket_qua"]


@pytest.mark.parametrize("tt, gt, dv, chao, ky_vong", [
    # hai ngưỡng nối bằng "hoặc": mỗi nhánh giữ dấu của mình
    ("thuoc_danh_sach", "≤ 2 nhịp/phút hoặc ≤ 1%", None, "1 nhịp/phút", "dat"),
    ("thuoc_danh_sach", "<= 2 nhịp/phút hoặc <= 1%", None, "0,5%", "dat"),
    ("thuoc_danh_sach", ">= 2 kg hoặc >= 3 cm", None, "5 kg", "dat"),
    ("thuoc_danh_sach", "≤ 2 nhịp/phút HOẶC 1%", None, "0,5%", "dat"),  # nhánh sau theo dấu nhánh trước
    ("<=", "≤ 2 hoặc 1%", "nhịp/phút", "1 nhịp/phút", "dat"),  # đơn vị chung ở cột đơn vị
    ("thuoc_danh_sach", "≤ 2 nhịp/phút hoặc ≤ 1%", None, "3 nhịp/phút", "can_lam_ro"),
    # sai số
    ("=", "2 m ±10", None, "2005 mm", "can_lam_ro"),  # không biết ±10 gì
    ("=", "2 m ±10 mm", None, "2005 mm", "dat"),
    ("=", "200 ± 10 khi tải", "mm", "205 mm", "dat"),
    ("bao_phu", "100-240 V", None, "100-240 V ±10%", "can_lam_ro"),
    ("bao_phu", "110-220 V", None, "100-240 V ±1%", "dat"),
    ("bao_phu", "50-300 V", None, "100-240 V ±10%", "khong_dat"),
])
def test_so_sanh_hoac_va_sai_so(tt, gt, dv, chao, ky_vong):
    assert _ss(tt, gt, dv, chao) == ky_vong


# ---------------------------------------------------------------- luật, parser, checklist, đoạn catalogue


def test_tu_khoa_co_dau_sao():
    from bid_core.phu_thuoc import doc_luat, kiem

    may = (True, "máy siêu âm chẩn đoán | arietta 750 | ")
    phu = [(False, x) for x in ("đầu dò c252", "sop-arietta750-62", "eu-9185b", "pm-ar850-h004")]
    thieu = lambda ds: {t["id"] for t in kiem([may, *ds], doc_luat())["thieu"]}
    assert "SA-13" in thieu(phu)
    assert "SA-13" not in thieu([*phu, (False, "giá đỡ | ezu-rvf1a")])
    assert "SA-13" not in thieu([*phu, (False, "tay đỡ | mp-fx-ava-401")])


def test_pdf_scan_co_chan_trang_egp_la_can_ocr():
    from bid_core.parser.pdf_reader import needs_ocr, pages_without_text

    chan = "Tài liệu được in từ Hệ thống e-GP tại địa chỉ http://muasamcong.mof.gov.vn 12"
    assert needs_ocr([chan] * 3)
    assert pages_without_text([chan, "Chương V. Yêu cầu về kỹ thuật của hàng hóa\n" + chan]) == [1]


def test_muc_1_bo_qua_muc_luc():
    from test_nlkn import _goi

    from bid_core.extract.checklist import muc1_hop_le

    goi = _goi(["Mục 1. Đánh giá tính hợp lệ của E-HSDT .... 40", "Mục 2. Tiêu chuẩn đánh giá về năng lực .... 41",
                "Mục 1. Đánh giá tính hợp lệ của E-HSDT", "1. Có bảo đảm dự thầu", "2. Có thỏa thuận liên danh",
                "Mục 2. Tiêu chuẩn đánh giá về năng lực", "1. Không thuộc Mục 1"])
    assert [x["quote"] for x in muc1_hop_le(goi)] == ["1. Có bảo đảm dự thầu", "2. Có thỏa thuận liên danh"]


def test_doi_chieu_trang_anh_khong_lot_chu_so_dau():
    from bid_core.doan_catalogue import _khop_ban_doc

    assert not _khop_ban_doc("100 mm", "Chiều dài 2100 mm")
    assert _khop_ban_doc("100 mm", "Chiều dài 100 mm")


def test_khoan_dung_truoc_cho_chen_khong_bi_coi_la_sua():
    from bid_core.law.tra_cuu import _cac_khoan

    assert _cac_khoan("Bổ sung khoản 6 vào sau khoản 5") == ["6"]
    assert _cac_khoan("Sửa đổi các khoản 1, 2 và 3 Điều 5") == ["1", "2", "3"]
    assert _cac_khoan("Khoản 2 và bổ sung khoản 2a vào sau khoản 2 Điều 21") == ["2", "2a"]
    assert _cac_khoan("Bãi bỏ khoản 3 và Điều 7") == ["3"]


def test_block_id_cuoi_dung_khoi_chua_diem_ket_thuc():
    from types import SimpleNamespace

    from bid_core.extract.quote import verify_quote

    ds = [SimpleNamespace(block_id=f"CV:{i}", van_ban=t) for i, t in enumerate(
        ["Máy thở xâm nhập và không xâm nhập dùng cho", "người lớn và trẻ em có màn hình cảm ứng", "Bảo hành 12"], 1)]
    r = verify_quote("Máy thở xâm nhập và không xâm nhập dùng cho người lớn và trẻ em, có màn hình cảm ứng", "CV:1",
                     ds, {b.block_id: i for i, b in enumerate(ds)})
    assert r.khop and r.block_id_cuoi == "CV:2"


@pytest.mark.parametrize("quote, text, ky_vong", [
    # khớp mờ không được tha sai con số
    ("Màn hình cảm ứng màu kích thước tối thiểu 12 inch, độ phân giải cao",
     "Màn hình cảm ứng màu kích thước tối thiểu 15 inch, độ phân giải cao, có tay cầm và pin dự phòng", False),
    ("Bảo hành 12 tháng", "Bảo hành 1 tháng kể từ ngày nghiệm thu", False),
    ("Bảo hành 12 tháng", "Bảo hành 1 tháng", False),
    ("Bảo hành 1 tháng", "Bảo hành 12 tháng", False),
    ("Bảo hành: ≥12 tháng kể từ ngày nghiệm thu", "- Bảo hành: ≥ 12 tháng kể từ ngày nghiệm thu hàng hóa", True),
    # quote ngắn lệch một ký tự, đoạn khớp mở đầu sau dấu ngoặc
    ("Dải đo từ 0 đến", "(Dải đo: từ 0 đến 300 mmHg) theo tiêu chuẩn của hãng sản xuất", True),
])
def test_khop_mo_giu_dung_con_so(quote, text, ky_vong):
    from bid_core.extract.quote import KHONG_KHOP, match_text

    assert (match_text(quote, text)[0] != KHONG_KHOP) is ky_vong


def test_vi_tri_khop_tren_chuoi_nfd():
    import unicodedata

    from bid_core.extract.quote import match_text

    nfd = unicodedata.normalize("NFD", "Độ phân giải của màn hình độ nét cao")
    for q in ("màn hình", "hình độ"):
        _, _, a, b = match_text(q, nfd)
        assert unicodedata.normalize("NFC", nfd[a:b]) == q


def test_trich_luat_sai_so_ngay_khong_khop():
    from bid_core.law.tra_cuu import NGUONG_QUOTE, similarity

    luat = "Thời gian chuẩn bị hồ sơ dự thầu tối thiểu là 18 ngày, kể từ ngày đầu tiên hồ sơ mời thầu được phát hành."
    assert similarity("Thời gian chuẩn bị hồ sơ dự thầu tối thiểu là 18 ngày kể từ ngày đầu tiên", luat) >= NGUONG_QUOTE
    assert similarity("Thời gian chuẩn bị hồ sơ dự thầu tối thiểu là 10 ngày, kể từ ngày đầu tiên", luat) < NGUONG_QUOTE


def test_18_2_cung_dong_voi_noi_dung():
    from bid_core.parser.egp import extract_lots

    duoi = "PP2600000001 Máy thở 1.000.000\nE-CDNT 18.4 Hoàn trả\nPP2600000008 mã ở mục khác"
    cung_dong = "E-CDNT 10.1 nhắc PP2600000009\nE-CDNT 18.2 Giá trị bảo đảm dự thầu:\n" + duoi
    assert [x["code"] for x in extract_lots([cung_dong], (0, 0))] == ["PP2600000001"]
    # "E-CDNT 18.2" chỉ là câu dẫn chiếu, bảng nằm chỗ khác: vẫn đọc cả chương như trước
    dan_chieu = "E-CDNT 18.2 áp dụng theo bảng dưới\nE-CDNT 18.4 Hoàn trả\nPP2600000001 Máy thở 1.000.000"
    assert [x["code"] for x in extract_lots([dan_chieu], (0, 0))] == ["PP2600000001"]


def test_link_trong_file_nen_tro_ra_ngoai_bi_bo(tmp_path, monkeypatch):
    import zipfile

    from bid_core.parser import attachments

    (tmp_path / "ngoai.docx").write_bytes(b"x")
    goi = tmp_path / "goi"
    goi.mkdir()
    with zipfile.ZipFile(goi / "File_IB.zip", "w") as z:
        z.writestr("long.rar", b"x")

    def gia_giai_nen(arc, dest):
        (dest / "trong.docx").write_bytes(b"x")
        (dest / "link.docx").symlink_to(tmp_path / "ngoai.docx")
        return True

    monkeypatch.setattr(attachments, "_extract_other", gia_giai_nen)
    try:
        files, _ = attachments.extract_attachments(goi, tmp_path / "ra")
    except OSError:
        pytest.skip("Windows chưa bật quyền tạo symlink")
    assert [f.name for f in files] == ["trong.docx"]


def test_ten_mat_hang_rong_khong_loi():
    import re

    from bid_core.extract.mat_hang import _mau_tu_dau

    assert not re.search(_mau_tu_dau(""), "bất kỳ")


# ---------------------------------------------------------------- HSMT sửa đổi


def _ghi_goi(d, khoi, yeu_cau=None):
    """khoi: [(block_id, tên file, văn bản)]."""
    p = d / "_parsed"
    p.mkdir(parents=True)
    (p / "package.json").write_text('{"meta": {"ma_tbmt": "IB1"}}', encoding="utf-8")
    (p / "chunks.json").write_text("{}", encoding="utf-8")
    (p / "blocks.jsonl").write_text("".join(json.dumps(
        {"tai_lieu": b.split(":")[0], "file": f, "block_id": b, "van_ban": t}, ensure_ascii=False) + "\n"
        for b, f, t in khoi), encoding="utf-8")
    if yeu_cau is not None:
        (p / "extract").mkdir()
        (p / "extract" / "ket_qua.json").write_text(json.dumps({"yeu_cau": yeu_cau}), encoding="utf-8")
    return d


def test_sua_doi_them_file_dinh_kem_khong_lam_lech_tai_lieu(tmp_path):
    from bid_core.extract.goi import load_goi
    from bid_core.sua_doi import so_sanh as so_ban

    cu = _ghi_goi(tmp_path / "cu", [("F1:1", "b.docx", "Nội dung b"), ("F2:1", "c.docx", "Nội dung c")])
    moi = _ghi_goi(tmp_path / "moi", [("F1:1", "a.docx", "File mới"), ("F2:1", "b.docx", "Nội dung b"),
                                      ("F3:1", "c.docx", "Nội dung c")])
    ss = so_ban(load_goi(cu), load_goi(moi))
    assert not ss["doi"] and not ss["bot"] and [d["block_id_moi"] for d in ss["them"]] == ["F1:1"]
    assert ss["anh_xa"] == {"F1:1": "F2:1", "F2:1": "F3:1"}


def test_sua_doi_khoi_them_chua_trich_va_khong_dem_hai_lan(tmp_path):
    from bid_core.sua_doi import chay

    yc = lambda b: {"id": f"YC-{b}", "block_id": b, "noi_dung": "", "quote": ""}
    cu = _ghi_goi(tmp_path / "cu", [("CV:1", "x", "Bảo hành 12 tháng"), ("CV:2", "x", "Giữ nguyên")], [yc("CV:1")])
    khoi = [("CV:1", "x", "Bảo hành 24 tháng"), ("CV:2", "x", "Giữ nguyên"), ("CV:3", "x", "Dòng thêm")]
    moi = _ghi_goi(tmp_path / "moi", khoi)
    chay(moi, cu)
    assert json.loads((moi / "_parsed/sua_doi.json").read_text(encoding="utf-8"))["khoi_them_chua_trich"] == ["CV:3"]
    ca_hai = _ghi_goi(tmp_path / "ca_hai", khoi, [yc("CV:1")])
    assert chay(ca_hai, cu)["thong_ke"]["yeu_cau_can_xem_lai"] == 1
