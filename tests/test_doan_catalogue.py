import pytest
from openpyxl import Workbook, load_workbook
from reportlab.pdfgen import canvas

from bid_core import doan_catalogue as dc
from bid_core.cau_hinh import khoa
from bid_core.db import connect

HDR = ["Mã model", "Cấp", "Vai trò", "Tên hàng hóa", "Hãng", "Model", "Xuất xứ", "SL", "ĐVT", "Mã hàng",
       "Bằng chứng", "Ghi chú", "Xác nhận"]
CHU = ["X100 Patient Monitor. This monitor is intended for continuous bedside monitoring of adult patients.",
       "Standard accessories: power cord PC - 01A, mounting pole with four casters, operator manual.",
       "Optional printer module WS-9 is available on request from the local distributor of the maker."]


def _pdf(p, trang):
    c = canvas.Canvas(str(p))
    for dong in trang:
        for i, s in enumerate(dong):
            c.drawString(40, 780 - 40 * i, s)
        c.showPage()
    c.save()


@pytest.fixture
def kho(tmp_path):
    goc = tmp_path / "kho" / "monitor"
    goc.mkdir(parents=True)
    _pdf(goc / "spec.pdf", [CHU, ["scan"]])  # trang 2 gần như không có chữ = trang ảnh
    wb = Workbook()
    ws = wb.active
    ws.title = "CauHinh_ChuanHang"
    ws.append(HDR)
    for ten, model, ma, bc in [("Máy theo dõi", "X100", "", "spec.pdf tr.1 (hãng)"),
                               ("Dây nguồn", "", "PC-01A", "spec.pdf tr.1 (hãng)"),
                               ("Cọc đỡ", "", "", "spec.pdf tr.1 (hãng)"),
                               ("Mô-đun in", "WS-90", "", "spec.pdf tr.1 (hãng)"),
                               ("Tem nhãn", "", "", "spec.pdf tr.2 (hãng)"),
                               ("Túi đựng", "", "", "bao-gia.docx (NCC)"),
                               ("Pin", "", "", "")]:
        ws.append(["X100", 0 if model == "X100" else 1, "x", ten, "H", model, "", 1, "cái", ma, bc, "", ""])
    wb.save(tmp_path / "x100.xlsx")
    conn = connect(":memory:")
    khoa(conn, "-", tmp_path / "x100.xlsx", "Người duyệt", "chuan_hang")
    return conn, tmp_path / "kho"


def _tt(conn):
    return {d["ten"]: d["trang_thai"] for d in dc.bang(conn)}


def test_nap_gan_theo_ma(kho):
    conn, goc = kho
    r = dc.nap(conn, goc)
    assert r["tai_lieu_moi"] == 1 and not r["loi"]
    tt = _tt(conn)
    assert tt["Máy theo dõi"] == tt["Dây nguồn"] == dc.CO  # "PC - 01A" trong tài liệu khớp mã PC-01A
    assert tt["Mô-đun in"] == dc.CHUA_CO  # WS-90 không phải WS-9
    assert tt["Túi đựng"] == dc.CHUA_DU and tt["Pin"] == dc.CHUA_CO
    x = next(d for d in dc.bang(conn) if d["ten"] == "Dây nguồn")["doan"][0]
    assert (x["file"], x["trang"], x["loai_nguon"]) == ("monitor/spec.pdf", 1, "hang")
    assert "PC - 01A" in x["van_ban"]
    assert dc.nap(conn, goc)["tai_lieu_moi"] == 0  # chạy lại không nạp trùng


def test_gan_quote_phai_khop(kho):
    conn, goc = kho
    dc.nap(conn, goc)
    r = dc.gan(conn, [{"ma_model": "X100", "ten": "Cọc đỡ", "quote": "mounting pole with four casters"},
                      {"ma_model": "X100", "ten": "Mô-đun in", "quote": "Printer prints 50 mm paper at 25 mm per second"},
                      {"ma_model": "X100", "ten": "Tem nhãn", "quote": "Label set"},
                      {"ma_model": "X100", "ten": "Không có", "quote": "x"}])
    assert r["da_gan"] == 2 and len(r["loi"]) == 2
    tt = _tt(conn)
    assert tt["Cọc đỡ"] == dc.CO and tt["Mô-đun in"] == dc.CHUA_CO
    assert tt["Tem nhãn"] == dc.CAN_XEM  # chép từ trang ảnh: không bao giờ tính là đã kiểm


def test_tai_lieu_doi_hoac_mat(kho, tmp_path):
    conn, goc = kho
    dc.nap(conn, goc)
    _pdf(goc / "monitor" / "spec.pdf", [CHU[:1], ["scan"]])
    assert any("khác bản đã nạp" in x for x in dc.nap(conn, goc)["loi"])
    (goc / "monitor" / "spec.pdf").unlink()
    assert any("không thấy file" in x for x in dc.nap(conn, goc)["loi"])


def test_tim_va_xuat(kho, tmp_path):
    conn, goc = kho
    dc.nap(conn, goc)
    assert dc.tim(conn, "X100", "printer WS-9")[0]["trang"] == 1
    assert dc.tim(conn, "X100", "ventilator") == [] and dc.tim(conn, "KHAC", "printer") == []
    dc.xuat(conn, tmp_path / "b.xlsx")
    rows = list(load_workbook(tmp_path / "b.xlsx")["DoanBangChung"].iter_rows(min_row=2, values_only=True))
    assert len(rows) == 7 and next(r for r in rows if r[1] == "Pin")[4] == "chưa có bằng chứng"


def test_tach_doan_khong_mat_chu():
    vb = "tu " * 400
    ds = dc.tach_doan(vb)
    assert max(map(len, ds)) <= dc.DAI_DOAN and " ".join(ds).split() == vb.split()


def test_doi_chieu_trang_anh(kho, tmp_path):
    conn, goc = kho
    dc.nap(conn, goc)
    doc = tmp_path / "doc"
    doc.mkdir()
    dong = {"ma_model": "X100", "ten": "Tem nhãn"}
    dc.gan(conn, [{**dong, "quote": "Label set for monitor housing, order code LB-2819"}])
    assert dc.doi_chieu_anh(conn, doc)["trang_chua_doc_lai"] == ["spec.pdf tr.2"]
    ban = doc / "spec-tr2.md"
    ban.write_text("| **Label set for monitor housing, order code**: | LB-2818 |", encoding="utf-8")
    assert len(dc.doi_chieu_anh(conn, doc)["cau_lech"]) == 1  # khớp mờ nhưng sai một số của mã
    assert _tt(conn)["Tem nhãn"] == dc.CAN_XEM
    ban.write_text("| **Label set for monitor housing,** |\n| :--- | --- |\n| order code: | LB-2819 |", encoding="utf-8")
    assert dc.doi_chieu_anh(conn, doc)["cau_khop"] == 1
    assert _tt(conn)["Tem nhãn"] == dc.DOI_CHIEU
    # sửa câu: hai câu mới thay câu cũ, phải đối chiếu lại
    dc.gan(conn, [{**dong, "quote": "Label set"}, {**dong, "quote": "LB-2819"}])
    x = next(d for d in dc.bang(conn) if d["ten"] == "Tem nhãn")
    assert [q["quote"] for q in x["doan"]] == ["Label set", "LB-2819"] and x["trang_thai"] == dc.CAN_XEM
