"""Test lớp bọc msc_* bằng một thư mục msc giả (script giả, không gọi mạng, không cần submodule)."""

import json
import textwrap

import pytest

from bid_core import msc
from bid_core.cli import main as cli_main

SECRET = "tok_ABCDEF1234567890"
COOKIE = "JSESSIONID=sess_9876543210ZYX; other=1"

FAKE = {
    # in lại argv + có token không, để test kiểm tham số truyền xuống
    "msc_ib_lookup.py": """
        import json, os, sys
        print(json.dumps({"status": "ok", "ib": sys.argv[-1], "argv": sys.argv[1:],
                          "result": {"notifyNo": sys.argv[-1], "name": "Gói X-quang"}}))
    """,
    "msc_tbmt_detail.py": """
        import json, sys
        print("<html><body>portal/login</body></html>")
        sys.exit(1)
    """,
    "msc_tbmt_precise.py": """
        import json, sys
        print(json.dumps({"status": "ok", "total": 1, "rows": [{"argv": sys.argv[1:]}]}))
    """,
    "msc_pl_lookup.py": """
        import json
        print(json.dumps({"status": "not_found", "error": "sai số PL"}))
    """,
    "msc_kh_precise.py": """
        import json, sys
        print(json.dumps({"status": "ok", "total": 0, "rows": [], "argv": sys.argv[1:]}))
    """,
    "msc_bid_pricing_search.py": """
        import json, os, sys
        # script thật đưa token vào URL: lớp bọc phải che
        print(json.dumps({"endpoint": "https://x/search?token=" + os.environ.get("MSC_SESSION_TOKEN", ""),
                          "cookie": os.environ.get("MSC_COOKIE", ""), "argv": sys.argv[1:],
                          "result": {"total": 1, "rows": [{"ky_ma_hieu": "MX9"}]}}))
    """,
    "msc_hidden_api_counts.py": """
                raise RuntimeError("invalid response format")
    """,
    "msc_expt_tbmt.py": """
        import json, sys
        print("dang xu ly...")
        print(json.dumps({"status": "ok", "argv": sys.argv[1:], "file": "a.md"}))
    """,
    "msc_exp_khlcnt.py": """
        import json, os, sys
        print(json.dumps({"status": "unsupported_detail_api", "argv": sys.argv[1:], "cwd": os.getcwd()}))
    """,
}


@pytest.fixture
def root(tmp_path, monkeypatch):
    for name, body in FAKE.items():
        p = tmp_path / "scripts" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(textwrap.dedent(body), encoding="utf-8")
    monkeypatch.setenv(msc.ROOT_ENV, str(tmp_path))
    monkeypatch.setenv(msc.WORK_ENV, str(tmp_path / "work"))
    monkeypatch.setenv(msc.DB_ENV, str(tmp_path / "bid.sqlite3"))
    monkeypatch.setenv("MSC_SESSION_TOKEN", SECRET)
    monkeypatch.setenv("MSC_COOKIE", COOKIE)
    return tmp_path


def _dumps(r) -> str:
    return json.dumps(r.to_dict(), ensure_ascii=False)


def test_tbmt_theo_ma(root):
    r = msc.msc_tbmt(code="ib2600622367")
    assert r.ok and r.code == "ok"
    assert r.data["argv"] == ["--ib", "IB2600622367"]


def test_tbmt_detail_phien_het_han_quy_ve_login_error(root):
    r = msc.msc_tbmt(code="IB2600622367", detail=True)
    assert not r.ok and r.code == "login_error"


def test_tbmt_theo_don_vi(root):
    r = msc.msc_tbmt(unit=" Bệnh viện A ", n=3)
    assert r.ok and r.data["rows"][0]["argv"] == ["Bệnh viện A", "-n", "3"]


@pytest.mark.parametrize(
    "kw", [{}, {"code": "IB123"}, {"code": "PL2600000001"}, {"unit": "BV", "n": 0}, {"unit": "BV", "n": 101}]
)
def test_tbmt_tham_so_sai(root, kw):
    r = msc.msc_tbmt(**kw)
    assert r.code == "invalid_args" and not r.ok


def test_khlcnt_not_found(root):
    r = msc.msc_khlcnt(code="PL2600000001")
    assert r.code == "not_found" and r.message == "sai số PL"


def test_khlcnt_loc_ngay(root):
    r = msc.msc_khlcnt(unit="BV A", n=2, date_from="2026-11-01", date_to="2026-11-30")
    assert r.data["argv"] == ["BV A", "-n", "2", "--date-from", "2026-11-01", "--date-to", "2026-11-30"]
    assert msc.msc_khlcnt(unit="BV A", date_from="01/11/2026").code == "invalid_args"


def test_price_che_token_va_cookie(root):
    r = msc.msc_price("máy X-quang", keyword_not="cũ")
    assert r.ok
    s = _dumps(r)
    assert SECRET not in s and "sess_9876543210ZYX" not in s
    assert "token=***" in s
    assert r.data["argv"][:4] == ["--tab", "thiet_bi_vat_tu_y_te", "--keyword", "máy X-quang"]
    assert r.data["argv"][-2:] == ["--keyword-not", "cũ"]


def test_price_tab_sai(root):
    assert msc.msc_price("x", tab="abc").code == "invalid_args"
    assert msc.msc_price("  ").code == "invalid_args"


def test_status_khong_token(root, monkeypatch):
    for n in msc.TOKEN_ENVS:
        monkeypatch.delenv(n, raising=False)
    r = msc.msc_status()
    assert r.code == "login_error" and r.data["token_present"] is False


def test_status_script_chet_la_login_error(root):
    r = msc.msc_status()
    assert r.code == "login_error" and r.data["token_present"] and not r.data["login_ok"]
    assert SECRET not in _dumps(r)


def test_export_tbmt_doc_dong_json_cuoi(root, tmp_path):
    r = msc.msc_export("IB2600622367", out_root=tmp_path / "out")
    assert r.ok and r.data["argv"] == ["--ib", "IB2600622367", "--out-root", str(tmp_path / "out")]


def test_export_khlcnt_unsupported_va_cwd_ngoai_vendor(root):
    r = msc.msc_export("PL2600000001")
    assert r.code == "unsupported" and r.data["argv"][:2] == ["--pl", "PL2600000001"]
    assert r.data["cwd"] == str(root / "work")


def test_watchlist(root):
    assert msc.msc_watchlist().data == {"count": 0, "units": []}
    r = msc.msc_watchlist("add", " ABC123 ", "BV A")
    assert r.ok and r.data["units"][0]["id"] == "abc123" and r.data["units"][0]["ten"] == "BV A"
    assert msc.msc_watchlist("add", "abc123").message == "Đã có trong danh sách"
    assert msc.msc_watchlist("remove", "khong_co").code == "not_found"
    assert msc.msc_watchlist("remove", "abc123").data["count"] == 0
    assert msc.msc_watchlist("add").code == "invalid_args"
    assert msc.msc_watchlist("drop").code == "invalid_args"


def test_nap_token_tu_dotenv(root, monkeypatch, tmp_path):
    for n in (*msc.TOKEN_ENVS, *msc.COOKIE_ENVS):
        monkeypatch.delenv(n, raising=False)
    (root / ".env").write_text('MSC_SESSION_TOKEN="tok_from_dotenv_123"\nOTHER=x\n', encoding="utf-8")
    r = msc.msc_price("máy siêu âm")
    assert r.ok and "tok_from_dotenv_123" not in _dumps(r) and "token=***" in r.data["endpoint"]
    assert "OTHER" not in msc.os.environ


def test_thieu_msc(tmp_path, monkeypatch):
    monkeypatch.setenv(msc.ROOT_ENV, str(tmp_path / "khong_co"))
    r = msc.msc_tbmt(code="IB2600622367")
    assert r.code == "msc_missing"


def test_timeout(root):
    def runner(*a, **k):
        raise msc.subprocess.TimeoutExpired(a[0], 1)

    assert msc.msc_tbmt(code="IB2600622367", runner=runner).code == "timeout"


def test_redact():
    s = msc.redact({"u": "https://a/b?x=1&token=abc.def-123&y=2", "h": ["Bearer eyJabc.def"]}, secrets=[])
    assert s == {"u": "https://a/b?x=1&token=***&y=2", "h": ["Bearer ***"]}


def test_cli_msc(root, capsys):
    assert cli_main(["msc", "tbmt", "--code", "IB2600622367"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["tool"] == "msc_tbmt" and out["ok"]
    assert cli_main(["msc", "status"]) == 1


def test_khong_co_cong_cu_nop_hay_ky():
    bad = ("upload", "submit", "sign", "nop", "ky_so")
    assert not [t for t in msc.TOOLS if any(b in t for b in bad)]


