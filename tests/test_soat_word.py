from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.shared import Cm

from bid_core import goi_nop, hsdt_word
from bid_core.extract.goi import load_goi
from bid_core.soat_word import soat
from tests.test_hsdt import _lap, goi, kh  # noqa: F401 - fixture


def _a4():
    d = Document()
    d.sections[0].page_width, d.sections[0].page_height = Cm(21), Cm(29.7)
    return d


def test_file_sach_khong_bao_gi(tmp_path):
    d = _a4()
    d.add_paragraph("Nhà thầu cam kết giao hàng... trong 30 ngày.")
    d.save(str(tmp_path / "a.docx"))
    assert soat(tmp_path / "a.docx") == []


def test_bao_cho_trong_kho_giay_phong_chu(tmp_path):
    d = Document()  # mặc định của python-docx là khổ Letter
    d.styles["Normal"].font.name = "Times New Roman"
    d.add_paragraph("Công ty: ……………… Số: ____ (Packing list)….")
    d.add_table(1, 1).cell(0, 0).text = "[cần điền]"
    d.add_paragraph().add_run("chữ khác phông").font.name = "Arial"
    d.add_comment(d.paragraphs[0].runs, text="xem lại")
    d.save(str(tmp_path / "a.docx"))
    loi = " | ".join(soat(tmp_path / "a.docx"))
    for x in ("3 chỗ trống", "không phải A4", "Arial", "chú thích"):
        assert x in loi


def test_thuyet_minh_trinh_bay(goi, kh):  # noqa: F811
    r = _lap(goi, kh)
    f = kh[1] / "ra" / "mau" / "Thuyet minh.docx"
    d = Document(str(f))
    s = d.sections[0]
    assert (round(s.page_width.cm, 1), round(s.page_height.cm, 1), round(s.left_margin.cm, 1)) == (21.0, 29.7, 3.0)
    assert "PAGE" in s.footer._element.xml and "BẢN DỰ THẢO" in s.header.paragraphs[0].text
    assert all("w:tblHeader" in t.rows[0]._tr.xml and "w:cantSplit" in t.rows[-1]._tr.xml for t in d.tables)
    assert any("Thuyet minh.docx" in x and "chỗ trống" in x for x in r["chua_duoc_nop"])
    assert any("Thuyet minh.docx" in k for k in goi_nop.kiem(r["goi_nop"])["word_can_sua"])


def test_mau_giu_huong_giay_cua_section_chua_mau(goi, tmp_path):  # noqa: F811
    d = Document()
    d.add_paragraph("Mẫu số 9B")
    d.add_paragraph("Chúng tôi cam kết giao hàng.")
    d.sections[0].orientation, d.sections[0].page_width, d.sections[0].page_height = (
        WD_ORIENT.LANDSCAPE, Cm(27.9), Cm(21.6))
    s = d.add_section(WD_SECTION.NEW_PAGE)
    s.orientation, s.page_width, s.page_height = WD_ORIENT.PORTRAIT, Cm(21.6), Cm(27.9)
    d.add_paragraph("Phần sau")
    d.core_properties.author = "Người soạn"
    d.save(str(goi / "Chuong V.docx"))
    hsdt_word._mau_docx({"ma": "B", "mau": {"tu": "CV:10", "den": "CV:11"}}, load_goi(goi), goi, tmp_path / "b.docx")
    k = Document(str(tmp_path / "b.docx"))
    assert [(round(x.page_width.cm, 1), round(x.page_height.cm, 1)) for x in k.sections] == [(29.7, 21.0)]
    assert k.core_properties.author == "" and [p.text for p in k.paragraphs if p.text][-1] == "Chúng tôi cam kết giao hàng."


def test_cam_ket_bo_lap_va_trung():
    ds = ["Cam kết: Cam kết cung cấp phụ kiện ≥ 8 năm", "Cam kết: Có bảng báo giá", "Cam kết: Nhà thầu cam kết cung cấp phụ kiện ≥ 8 năm.",
          "Cam kết: Có bảng báo giá (có hiệu lực báo giá)."]
    assert hsdt_word._cam_ket(ds) == ["Cung cấp phụ kiện ≥ 8 năm.", "Có bảng báo giá (có hiệu lực báo giá)."]
    assert hsdt_word._hoa_dau("- kV, mAs") == "kV, mAs" and hsdt_word._hoa_dau("+ in nhiệt") == "In nhiệt"
    assert hsdt_word._hoa_dau("'- mm") == "mm"
