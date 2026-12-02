"""Test lưu kết quả tra cứu muasamcong (đọc qua trình duyệt) và danh sách theo dõi. Không mạng."""

import json

import pytest

from bid_core import muasamcong as m
from bid_core.cli import main as cli_main

URL = "https://muasamcong.mof.gov.vn/web/guest/contractor-selection?p=IB2600622367"


@pytest.fixture(autouse=True)
def dirs(tmp_path, monkeypatch):
    monkeypatch.setenv(m.HSMT_ENV, str(tmp_path / "HSMT"))
    monkeypatch.setenv(m.DATA_ENV, str(tmp_path / "data"))
    monkeypatch.setenv(m.DB_ENV, str(tmp_path / "bid.sqlite3"))
    return tmp_path


def test_luu_tbmt_chi_ghi_them(dirs):
    r = m.msc_luu_tra_cuu("tbmt", " ib2600622367 ", {"Tên gói thầu": "X-quang"}, URL)
    assert r.ok and r.data["so_ban_ghi"] == 1
    r = m.msc_luu_tra_cuu("bien_ban_mo_thau", "IB2600622367", {"Số nhà thầu tham dự": "3"}, URL)
    assert r.data["so_ban_ghi"] == 2
    doc = json.loads((dirs / "HSMT" / "IB2600622367" / "tra_cuu.json").read_text(encoding="utf-8"))
    assert [b["loai"] for b in doc["ban_ghi"]] == ["tbmt", "bien_ban_mo_thau"]
    assert doc["ban_ghi"][0]["url"] == URL and doc["ban_ghi"][0]["doc_luc"]
    assert doc["ban_ghi"][0]["nguon"] == "trinh_duyet_nguoi_dung"


def test_luu_khlcnt_va_gia(dirs):
    assert m.msc_luu_tra_cuu("khlcnt", "PL2600000001", {"Tên KHLCNT": "a"}, URL).ok
    assert (dirs / "data" / "tra_cuu" / "khlcnt" / "PL2600000001.json").exists()
    r = m.msc_luu_tra_cuu("gia", "Máy siêu âm", [{"don_gia": "1.000.000"}], URL)
    assert r.ok and r.data["file"].endswith("_may-sieu-am.json")


@pytest.mark.parametrize(
    "args",
    [
        ("abc", "IB2600622367", {"a": 1}, URL),
        ("tbmt", "PL2600000001", {"a": 1}, URL),
        ("khlcnt", "IB2600622367", {"a": 1}, URL),
        ("tbmt", "IB2600622367", {}, URL),
        ("tbmt", "IB2600622367", {"a": 1}, "https://evil.example/x"),
        ("tbmt", "IB2600622367", {"a": 1}, ""),
        ("gia", "  ", {"a": 1}, URL),
    ],
)
def test_tham_so_sai(args):
    assert m.msc_luu_tra_cuu(*args).code == "invalid_args"


def test_file_hong_duoc_giu_lai(dirs):
    p = dirs / "HSMT" / "IB2600622367" / "tra_cuu.json"
    p.parent.mkdir(parents=True)
    p.write_text("{hong", encoding="utf-8")
    r = m.msc_luu_tra_cuu("tbmt", "IB2600622367", {"a": 1}, URL)
    assert r.ok and r.canh_bao and len(list(p.parent.glob("tra_cuu.hong-*.json"))) == 1


def test_watchlist():
    assert m.msc_watchlist().data == {"count": 0, "units": []}
    r = m.msc_watchlist("add", " ABC123 ", "BV A")
    assert r.ok and r.data["units"][0] == {"id": "abc123", "ten": "BV A", "them_luc": r.data["units"][0]["them_luc"]}
    assert m.msc_watchlist("add", "abc123").message == "Đã có trong danh sách"
    assert m.msc_watchlist("remove", "khong_co").code == "not_found"
    assert m.msc_watchlist("remove", "abc123").data["count"] == 0
    assert m.msc_watchlist("add").code == "invalid_args"
    assert m.msc_watchlist("drop").code == "invalid_args"


def test_cli_watchlist(capsys):
    assert cli_main(["msc-watchlist", "add", "--id", "x1", "--name", "BV"]) == 0
    assert json.loads(capsys.readouterr().out)["data"]["count"] == 1


def test_khong_con_cong_cu_goi_api_an():
    import mcp_server.server as s

    for name in ("msc_status", "msc_tbmt", "msc_khlcnt", "msc_price", "msc_export"):
        assert not hasattr(s, name)
