"""1.11: nhật ký đối chiếu — sửa một file bằng chứng thì kết luận liên quan chuyển "cần kiểm lại"."""

import sqlite3

import pytest

from bid_core.cli import main
from bid_core.db import connect
from bid_core.doi_chieu import ghi, hien_hanh, kiem_lai

IB = "IB0000000001"


@pytest.fixture
def kho(tmp_path):
    (tmp_path / "co.pdf").write_bytes(b"CO goc")
    (tmp_path / "catalogue.pdf").write_bytes(b"catalogue goc")
    (tmp_path / "bao_gia.xlsx").write_bytes(b"bao gia")
    conn = connect(tmp_path / "bid.sqlite3")
    ghi(conn, IB, "xuat_xu:lo1", "dap_ung", [{"file": "co.pdf", "loai_nguon": "phap_ly", "trang": 2}], goc=tmp_path)
    ghi(conn, IB, "ky_thuat:lo1:kV", "dap_ung", [{"file": "catalogue.pdf", "loai_nguon": "hang"}], goc=tmp_path)
    ghi(conn, IB, "gia:lo1", "dap_ung", [{"file": "bao_gia.xlsx", "loai_nguon": "ncc_tu_soan"}], goc=tmp_path)
    ghi(conn, IB, "nang_luc:hd_tuong_tu", "can_lam_ro", [], goc=tmp_path)
    yield conn, tmp_path
    conn.close()


def test_sua_bang_chung_thi_can_kiem_lai(kho):
    conn, goc = kho
    assert kiem_lai(conn, IB, goc)["can_kiem_lai_moi"] == []
    (goc / "catalogue.pdf").write_bytes(b"catalogue ban moi")
    (goc / "co.pdf").unlink()
    r = kiem_lai(conn, IB, goc)
    assert {x["tieu_chi"]: x["thay_doi"][0]["loai"] for x in r["can_kiem_lai_moi"]} == {
        "ky_thuat:lo1:kV": "doi_noi_dung", "xuat_xu:lo1": "mat_file"}
    tt = {k["tieu_chi"]: k["trang_thai"] for k in hien_hanh(conn, IB)}
    assert tt == {"xuat_xu:lo1": "can_kiem_lai", "ky_thuat:lo1:kV": "can_kiem_lai",
                  "gia:lo1": "ghi", "nang_luc:hd_tuong_tu": "ghi"}
    # chạy lại không ghi trùng, vẫn báo đang chờ
    r2 = kiem_lai(conn, IB, goc)
    assert r2["can_kiem_lai_moi"] == [] and len(r2["dang_cho_kiem_lai"]) == 2
    # ghi lại kết luận trên bằng chứng mới thì hết cần kiểm lại
    ghi(conn, IB, "ky_thuat:lo1:kV", "dap_ung", [{"file": "catalogue.pdf", "loai_nguon": "hang"}], goc=goc)
    assert len(kiem_lai(conn, IB, goc)["dang_cho_kiem_lai"]) == 1


def test_chi_ghi_them_va_trang_thai_bang_chung(kho):
    conn, goc = kho
    kl = {k["tieu_chi"]: k for k in hien_hanh(conn, IB)}
    assert kl["xuat_xu:lo1"]["trang_thai_bang_chung"] == "co"
    assert kl["gia:lo1"]["trang_thai_bang_chung"] == "chua_du"  # chỉ có báo giá
    assert kl["nang_luc:hd_tuong_tu"]["trang_thai_bang_chung"] == "chua_co_bang_chung"
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE nhat_ky SET ly_do='x'")
    with pytest.raises(FileNotFoundError):
        ghi(conn, IB, "x", "dap_ung", [{"file": "khong_co.pdf", "loai_nguon": "hang"}], goc=goc)
    with pytest.raises(ValueError):
        ghi(conn, IB, "x", "dap_ung", [{"file": "co.pdf", "loai_nguon": "web"}], goc=goc)


def test_cli_doi_chieu(kho, capsys):
    _, goc = kho
    db = str(goc / "bid.sqlite3")
    assert main(["doi-chieu", IB, "--goc", str(goc), "--db", db]) == 0
    (goc / "bao_gia.xlsx").write_bytes(b"bao gia sua")
    assert main(["doi-chieu", IB, "--goc", str(goc), "--db", db]) == 1
    assert "gia:lo1" in capsys.readouterr().out
