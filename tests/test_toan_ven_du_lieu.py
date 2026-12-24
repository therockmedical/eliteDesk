"""Toàn vẹn dữ liệu (bản review 24/12/2026): khóa cấu hình, bằng chứng, nhận HSMT, công cụ MCP."""

import asyncio
import json
import os
import sqlite3
import time
from pathlib import Path

import pytest
from test_cau_hinh import DONG, _xlsx

from bid_core import doi_chieu
from bid_core.cau_hinh import khoa
from bid_core.db import connect

ROOT = Path(__file__).resolve().parents[1]
IB = "IB2600000001"


def test_quay_lai_ban_cu_la_phien_ban_moi_kem_khac_biet(tmp_path):
    conn = connect()
    d2 = [x[:] for x in DONG if x[0] == "PP1"]
    d2[0][5] = "M1-plus"
    d2.pop()  # bỏ giấy in
    v1 = khoa(conn, IB, _xlsx(tmp_path, DONG), "A")["PP1"]
    v2 = khoa(conn, IB, _xlsx(tmp_path, d2, "2.xlsx"), "A")["PP1"]
    v3 = khoa(conn, IB, _xlsx(tmp_path, DONG, "3.xlsx"), "A")["PP1"]
    assert "khac_biet" not in v1
    assert v2["khac_biet"] == {"tu_phien_ban": 1, "them": [], "bot": ["Giấy in"],
                               "doi": [{"ten": "Máy A", "cot": "model", "cu": "M1", "moi": "M1-plus"}]}
    assert v3["phien_ban"] == 3 and v3["sha256"] == v1["sha256"] and v3["khac_biet"]["them"] == ["Giấy in"]
    log = conn.execute("SELECT gia_tri_moi FROM nhat_ky WHERE dong_id=?", (f"{IB}|PP1|chao|v2",)).fetchone()[0]
    assert json.loads(log)["khac_biet"] == v2["khac_biet"]


def test_loi_giua_chung_thi_khong_khoa_phan_nao(tmp_path):
    conn = connect()
    conn.execute("CREATE TRIGGER gia_loi BEFORE INSERT ON dong_cau_hinh WHEN NEW.ma_phan='PP2' "
                 "BEGIN SELECT RAISE(ABORT,'loi'); END")
    with pytest.raises(sqlite3.IntegrityError):
        khoa(conn, IB, _xlsx(tmp_path, DONG), "A")
    assert conn.execute("SELECT COUNT(*) FROM dong_cau_hinh").fetchone()[0] == 0


def test_cau_hinh_da_khoa_khong_xoa_duoc_ke_ca_csdl_cu(tmp_path):
    db = tmp_path / "bid.sqlite3"
    conn = connect(db)
    khoa(conn, IB, _xlsx(tmp_path, DONG), "A")
    conn.execute("DROP TRIGGER cau_hinh_khong_xoa")  # như CSDL tạo trước khi có trigger
    conn.close()
    conn = connect(db)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM dong_cau_hinh")
    conn.close()


def test_bang_chung_phai_nam_trong_goc(tmp_path):
    goc = tmp_path / "data"
    goc.mkdir()
    (tmp_path / "ngoai.pdf").write_bytes(b"x")
    (goc / "trong.pdf").write_bytes(b"x")
    conn = connect()
    for f in ("../ngoai.pdf", str(tmp_path / "ngoai.pdf")):
        with pytest.raises(ValueError, match="ngoài thư mục gốc"):
            doi_chieu.ghi(conn, IB, "a", "dat", [{"file": f, "loai_nguon": "hang"}], goc=goc)
    with pytest.raises(ValueError, match="ngay_tai"):
        doi_chieu.ghi(conn, IB, "a", "dat", [{"file": "trong.pdf", "loai_nguon": "hang", "url": "https://x"}], goc=goc)
    doi_chieu.ghi(conn, IB, "a", "dat", [{"file": "ngoai.pdf", "loai_nguon": "hang"}], goc=tmp_path)
    # bản ghi cũ trỏ ra ngoài gốc: báo cần kiểm lại, không đọc file
    conn.execute("INSERT INTO nhat_ky (bang, dong_id, hanh_dong, gia_tri_moi) SELECT bang, dong_id, hanh_dong, "
                 "replace(gia_tri_moi, 'ngoai.pdf', '../ngoai.pdf') FROM nhat_ky")
    r = doi_chieu.kiem_lai(conn, IB, goc)
    assert r["can_kiem_lai_moi"][0]["thay_doi"] == [{"file": "../ngoai.pdf", "loai": "ngoai_thu_muc_goc"}]


def test_nhan_hsmt_bo_excel_hong_va_file_pdf_cu(tmp_path):
    from reportlab.pdfgen import canvas

    from bid_core.hsmt_import import hsmt_import

    src = tmp_path / "tai"
    src.mkdir()
    pdf = src / "hsmt.pdf"
    c = canvas.Canvas(str(pdf))
    c.drawString(50, 700, IB)
    c.save()
    (src / f"a_{IB}.xlsx").write_bytes(b"<html>")
    (src / f"b_{IB}.xlsx").write_bytes(b"PK\x03\x04")
    cu = time.time() - 10 * 86400
    for i, p in enumerate(sorted(src.iterdir())):
        os.utime(p, (cu - i, cu - i))
    dich = tmp_path / "kho"
    (dich / IB).mkdir(parents=True)
    (dich / IB / "manifest.json").write_text("{hỏng", encoding="utf-8")
    r = hsmt_import(IB, pdf, out_root=dich)
    assert r.ok and [f["nguon"] for f in r.files] == ["hsmt.pdf", f"b_{IB}.xlsx"]
    assert any("không phải Excel" in w for w in r.canh_bao)
    assert len(list((dich / IB).glob("manifest.hong-*.json"))) == 1


def test_quyet_dinh_go_dang_nfd():
    import unicodedata

    from bid_core.extract.duyet import phan_tich

    assert phan_tich(unicodedata.normalize("NFD", "Đúng: ok"))[0] == "dung"


def test_luu_tra_cuu_can_https():
    from bid_core.muasamcong import msc_luu_tra_cuu

    assert not msc_luu_tra_cuu("gia", "x", {"a": 1}, "ftp://muasamcong.mof.gov.vn/x").ok


def test_mcp_moi_cong_cu_dang_ky_va_nhan_dang_du_lieu(tmp_path, monkeypatch):
    server = pytest.importorskip("mcp_server.server")
    monkeypatch.setenv("BID_HOME", str(tmp_path))

    async def chay():
        tools = {t.name: t for t in await server.mcp.list_tools()}
        await server.mcp.call_tool("msc_luu_tra_cuu", {
            "loai": "gia", "ma": "máy thở", "du_lieu": [{"gia": 1}], "url": "https://muasamcong.mof.gov.vn/x"})
        return tools, await server.bid_status()

    monkeypatch.delenv("BID_DATA_DIR", raising=False)
    tools, st = asyncio.run(chay())
    assert set(st["tools"]) == set(tools) and len(tools) >= 21
    assert all(t.description for t in tools.values())
    assert len(list((tmp_path / "data/tra_cuu/gia").glob("*.json"))) == 1


@pytest.mark.parametrize("a, b", [("project-docs/schema/bid.sql", "bid_core/schema.sql"),
                                  ("project-docs/schema/hsmt_extract.schema.json", "references/hsmt_extract.schema.json")])
def test_ban_sao_schema_dong_bo(a, b):
    assert (ROOT / a).read_text(encoding="utf-8") == (ROOT / b).read_text(encoding="utf-8")
