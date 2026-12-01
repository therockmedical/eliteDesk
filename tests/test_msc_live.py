"""Test thật với muasamcong qua vendor/msc. CHỈ chạy trên máy người dùng (CI không có submodule msc).

Bật: đặt BID_MSC_LIVE=1, có MSC_SESSION_TOKEN + MSC_COOKIE (biến môi trường hoặc .env), rồi
    pytest -q tests/test_msc_live.py
Đổi bộ mã: BID_MSC_LIVE_CODES="IB...,IB...,PL...".
Đạt khi mỗi mã trả `ok`, hoặc trả `login_error` rõ ràng (không văng lỗi, không lộ token).
"""

import json
import os

import pytest

from bid_core import msc

DEFAULT_CODES = "IB2600622133,IB2600622367,IB2600617857,IB2600610309"
CODES = [c.strip() for c in os.environ.get("BID_MSC_LIVE_CODES", DEFAULT_CODES).split(",") if c.strip()]

pytestmark = pytest.mark.skipif(os.environ.get("BID_MSC_LIVE") != "1", reason="chỉ chạy khi BID_MSC_LIVE=1")


def _secrets_absent(r):
    s = json.dumps(r.to_dict(), ensure_ascii=False)
    for name in (*msc.TOKEN_ENVS, *msc.COOKIE_ENVS):
        v = os.environ.get(name)
        if v and len(v) >= 6:
            assert v not in s, f"lộ {name}"


def test_status():
    r = msc.msc_status()
    _secrets_absent(r)
    assert r.code in ("ok", "login_error"), r.to_dict()


@pytest.mark.parametrize("code", CODES)
def test_tra_ma(code):
    fn = msc.msc_tbmt if code.startswith("IB") else msc.msc_khlcnt
    r = fn(code=code, detail=True)
    _secrets_absent(r)
    assert r.code in ("ok", "login_error", "not_found", "unsupported"), r.to_dict()
    if r.ok and code.startswith("IB"):
        assert set(r.data["tabs"]) >= {"thong_bao_moi_thau", "bien_ban_mo_thau", "ket_qua_lua_chon_nha_thau"}


def test_gia():
    r = msc.msc_price("máy siêu âm", page_size=5)
    _secrets_absent(r)
    assert r.code in ("ok", "login_error"), r.to_dict()
