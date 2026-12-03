"""Test nhận E-HSMT vừa tải vào HSMT-HSDT/<IB>/ (không mạng)."""

import json
import os
import time

import pytest

from bid_core.cli import main as cli_main
from bid_core.hsmt_import import hsmt_import

pytest.importorskip("reportlab")
from reportlab.pdfgen import canvas

IB = "IB2600622367"


def _pdf(path, text):
    c = canvas.Canvas(str(path))
    c.drawString(72, 750, text)
    c.showPage()
    c.drawString(72, 750, "Trang 2")
    c.save()
    return path


def _xlsx(path):
    path.write_bytes(b"PK\x03\x04" + b"0" * 100)
    return path


@pytest.fixture
def dl(tmp_path):
    d = tmp_path / "Downloads"
    d.mkdir()
    return d


def test_nhan_dung_ib_va_ghi_manifest(dl, tmp_path):
    _pdf(dl / "khac.pdf", "So TBMT: IB2600000001")
    time.sleep(0.01)
    _pdf(dl / "egp_xyz.pdf", f"E-HSMT So TBMT: {IB}")
    _xlsx(dl / "export.xlsx")
    out = tmp_path / "HSMT"
    r = hsmt_import(" ib2600622367 ", dl, url="https://muasamcong.mof.gov.vn/x", out_root=out)
    assert r.ok and r.code == "needs_review"
    names = {f["ten"] for f in r.files}
    assert names == {f"E-HSMT_{IB}.pdf", f"Pham_vi_cung_cap_{IB}.xlsx"}
    pdf = next(f for f in r.files if f["loai"] == "e_hsmt_pdf")
    assert pdf["nguon"] == "egp_xyz.pdf" and pdf["so_trang"] == 2 and len(pdf["sha256"]) == 64
    m = json.loads((out / IB / "manifest.json").read_text(encoding="utf-8"))
    assert m["ma_tbmt"] == IB and m["lan_tai"][0]["url"] == "https://muasamcong.mof.gov.vn/x"


def test_khong_ghi_de_ban_khac_noi_dung(dl, tmp_path):
    out = tmp_path / "HSMT"
    _pdf(dl / "a.pdf", f"{IB} ban 1")
    assert hsmt_import(IB, dl, out_root=out).ok
    r2 = hsmt_import(IB, dl, out_root=out)
    assert r2.files[0]["da_co"] is True
    _pdf(dl / "a.pdf", f"{IB} ban sua doi")
    r3 = hsmt_import(IB, dl, out_root=out)
    assert r3.files[0]["ten"].startswith(f"E-HSMT_{IB}__")
    assert any("khác nội dung" in w for w in r3.canh_bao)
    assert len(list((out / IB).glob("*.pdf"))) == 2
    m = json.loads((out / IB / "manifest.json").read_text(encoding="utf-8"))
    assert len(m["lan_tai"]) == 3


def test_chi_co_pdf_goi_khac(dl, tmp_path):
    _pdf(dl / "khac.pdf", "IB2600000001")
    r = hsmt_import(IB, dl, out_root=tmp_path / "H")
    assert r.code == "pdf_wrong_ib" and not r.ok
    assert not (tmp_path / "H").exists()


def test_file_gia_pdf_va_cu(dl, tmp_path):
    (dl / "x.pdf").write_bytes(b"<html>login</html>")
    assert hsmt_import(IB, dl, out_root=tmp_path).code == "pdf_invalid"
    p = _pdf(dl / "old.pdf", IB)
    old = time.time() - 48 * 3600
    os.utime(p, (old, old))
    (dl / "x.pdf").unlink()
    assert hsmt_import(IB, dl, out_root=tmp_path).code == "pdf_missing"


def test_ib_sai(dl):
    assert hsmt_import("IB12", dl).code == "invalid_args"


def test_xls_cu_va_khong_excel(dl, tmp_path):
    _pdf(dl / "a.pdf", IB)
    r = hsmt_import(IB, dl, out_root=tmp_path)
    assert r.code == "ok" and any("Xuất Excel" in w for w in r.canh_bao)
    (dl / "b.xls").write_bytes(bytes.fromhex("D0CF11E0A1B11AE1") + b"0" * 50)
    r = hsmt_import(IB, dl, out_root=tmp_path)
    assert any(f["ten"] == f"Pham_vi_cung_cap_{IB}.xls" for f in r.files)


def test_cli(dl, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("BID_HSMT_DIR", str(tmp_path / "H"))
    _pdf(dl / "a.pdf", IB)
    assert cli_main(["hsmt-import", IB, "--src", str(dl)]) == 0
    assert json.loads(capsys.readouterr().out)["thu_muc"] == str(tmp_path / "H" / IB)


def test_excel_theo_ten_co_ma_ib(dl, tmp_path):
    _pdf(dl / "Phạm vi cung cấp.pdf", f"So TBMT {IB}")
    _xlsx(dl / "Mẫu số 02B_IB2600000001.xlsx")
    _xlsx(dl / f"Mẫu số 02B. PHẠM VI CUNG CẤP_{IB}.xlsx")
    r = hsmt_import(IB, dl, out_root=tmp_path)
    assert r.code == "ok" and not r.canh_bao
    x = next(f for f in r.files if f["loai"] == "pham_vi_xlsx")
    assert x["nguon"].endswith(f"_{IB}.xlsx")
