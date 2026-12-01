"""Test hạng mục 0.4: dịch vụ token chỉ nghe loopback và bắt khóa X-Bid-Key."""

import asyncio

import pytest

from bid_core.msc_token_guard import ApiKeyMiddleware, UnsafeHostError, check_loopback, require_key

KEY = "k" * 32


@pytest.mark.parametrize("host", ["127.0.0.1", "::1", "localhost", "127.0.0.2"])
def test_loopback_hop_le(host):
    assert check_loopback(host) == host


@pytest.mark.parametrize("host", ["0.0.0.0", "::", "192.168.1.10", "host.docker.internal", ""])
def test_tu_choi_host_mo(host):
    with pytest.raises(UnsafeHostError):
        check_loopback(host)


@pytest.mark.parametrize("key", [None, "", "ngan"])
def test_khoa_bat_buoc(key):
    with pytest.raises(ValueError):
        require_key(key)


async def _app(scope, receive, send):
    await send({"type": "http.response.start", "status": 200, "headers": []})
    await send({"type": "http.response.body", "body": b"tokens"})


def _call(path, headers=()):
    sent = []

    async def send(msg):
        sent.append(msg)

    async def receive():
        return {"type": "http.request"}

    mw = ApiKeyMiddleware(_app, KEY)
    asyncio.run(mw({"type": "http", "path": path, "headers": list(headers)}, receive, send))
    return sent[0]["status"], sent[1]["body"]


def test_thieu_khoa_401():
    assert _call("/msc/tokens")[0] == 401


def test_sai_khoa_401():
    assert _call("/msc/tokens", [(b"x-bid-key", b"x" * 32)])[0] == 401


def test_dung_khoa_200():
    assert _call("/msc/tokens", [(b"X-Bid-Key", KEY.encode())]) == (200, b"tokens")


def test_health_khong_can_khoa():
    assert _call("/msc/health")[0] == 200
