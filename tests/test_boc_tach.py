from pathlib import Path

import pytest
from PIL import Image
from reportlab.pdfgen import canvas

from bid_core import boc_tach as bt

CAU = "Registration number 2400001 issued on 01/02/2026 for ABC-100"


def _anh(p: Path) -> Path:
    Image.new("RGB", (300, 400), "white").save(p)
    return p


def _pdf(p: Path, *, scan_co_chu=False, anh_nen=False) -> Path:
    c = canvas.Canvas(str(p), pagesize=(300, 400))
    if anh_nen:
        c.drawImage(str(_anh(p.with_suffix(".png"))), 0, 0, 300, 400)
    c.drawString(5, 200, CAU)
    if scan_co_chu:
        c.drawImage(str(_anh(p.with_suffix(".png"))), 0, 0, 300, 400)
    c.showPage()
    c.drawImage(str(_anh(p.parent / "trang.png")), 0, 0, 300, 400)
    c.save()
    return p


def test_trang_co_chu_lay_bang_code_trang_anh_cho_doc(tmp_path):
    f, ra = _pdf(tmp_path / "giay.pdf"), tmp_path / "ra"
    r = bt.boc([f], ra)
    x = r["file"][0]
    assert (x["so_trang"], x["trang_lop_chu"], r["con_phai_doc"]) == (2, 1, 1)
    assert CAU not in str(r)
    anh = Path(x["can_doc"][0])
    assert anh.name == "tr-2.png" and max(Image.open(anh).size) == pytest.approx(2200, abs=2)
    assert bt.kiem_trich(f, ra, 1, CAU) == bt.KHOP
    assert bt.kiem_trich(f, ra, 1, CAU.replace("2400001", "2400007")) == bt.LECH
    assert bt.kiem_trich(f, ra, 2, "Hiệu lực đến 31/12/2027") == bt.CHUA_DOC

    ban_doc = anh.with_suffix(".md")
    ban_doc.write_text("| Hiệu lực | đến 31/12/2027 |", encoding="utf-8")
    assert bt.boc([f], ra)["con_phai_doc"] == 0
    assert ban_doc.read_text(encoding="utf-8").startswith("| Hiệu lực")  # chạy lại không mất bản đọc
    assert bt.kiem_trich(f, ra, 2, "Hiệu lực đến 31/12/2027") == bt.DOC_ANH


def test_ban_scan_co_lop_chu_van_doc_anh_va_file_doi_phai_boc_lai(tmp_path):
    f, ra = _pdf(tmp_path / "giay.pdf", scan_co_chu=True), tmp_path / "ra"
    assert bt.boc([f], ra)["con_phai_doc"] == 2
    f.write_bytes(f.read_bytes() + b"\n%")
    assert bt.kiem_trich(f, ra, 1, CAU) == bt.CHUA_DOC


def test_anh_nen_duoi_chu_that_thi_lay_lop_chu(tmp_path):
    assert bt.boc([_pdf(tmp_path / "giay.pdf", anh_nen=True)], tmp_path / "ra")["file"][0]["trang_lop_chu"] == 1


def test_thu_muc_anh_roi_va_file_hong(tmp_path):
    d = tmp_path / "ho-so"
    d.mkdir()
    _anh(d / "anh.JPG")
    (d / "hong.pdf").write_bytes(b"khong phai pdf")
    r = bt.boc([d, tmp_path / "khong-co.pdf"], tmp_path / "ra")
    assert [Path(x["can_doc"][0]).name for x in r["file"]] == ["tr-1.jpg"]
    assert len(r["loi"]) == 2


def test_ngay_dao_thang():
    for cau in ("Expiry Date: 2027-04-05", "Ngày 05 tháng 04 năm 2027", "hết hạn 05-04-2027"):
        assert bt.ngay_la("05/04/2027", cau) == []
        assert bt.ngay_la("04/05/2027", cau) == ["04/05/2027"]
