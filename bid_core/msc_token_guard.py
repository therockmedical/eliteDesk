"""Hạng mục 0.4: chạy `msc_token_service` an toàn mà không sửa repo `msc` gốc.

Vấn đề: `vendor/msc/scripts/msc_token_service.py` (FastAPI) không kiểm khóa truy cập, còn README/SKILL
của `msc` hướng dẫn chạy `uvicorn ... --host 0.0.0.0`. Như vậy ai trong mạng LAN cũng lấy được bearer
token muasamcong qua `GET /msc/tokens`.

Bản vá tạm (patch trong repo này):
- Chỉ cho nghe trên địa chỉ loopback (`127.0.0.1`, `::1`, `localhost`); địa chỉ khác bị từ chối.
- Bọc app bằng middleware ASGI bắt buộc header `X-Bid-Key` khớp biến môi trường `MSC_TOKEN_SERVICE_KEY`
  (so sánh hằng thời gian). Riêng `/msc/health` không cần khóa.
- Không ghi khóa, token hay cookie ra log.

Chạy: `bid msc-token-service` (mặc định 127.0.0.1:8789). Lớp bọc `msc_*` (bid_core.msc) KHÔNG cần dịch vụ
này: nó đọc token từ biến môi trường. Chỉ chạy dịch vụ khi thật sự cần cấp token cho tiến trình khác.
"""

from __future__ import annotations

import hmac
import importlib.util
import ipaddress
import os
import sys
from pathlib import Path
from typing import Any

KEY_ENV = "MSC_TOKEN_SERVICE_KEY"
KEY_HEADER = b"x-bid-key"
PUBLIC_PATHS = frozenset({"/msc/health"})
DEFAULT_PORT = 8789


class UnsafeHostError(ValueError):
    """Địa chỉ nghe không phải loopback."""


def check_loopback(host: str) -> str:
    """Trả lại host nếu là loopback, ngược lại raise UnsafeHostError."""
    if host == "localhost":
        return host
    try:
        ip = ipaddress.ip_address(host)
    except ValueError as e:
        raise UnsafeHostError(f"Host không hợp lệ: {host!r}; chỉ cho phép 127.0.0.1, ::1, localhost") from e
    if not ip.is_loopback:
        raise UnsafeHostError(
            f"Từ chối nghe trên {host}: dịch vụ token chỉ được nghe trên loopback (CLAUDE.md, mục bảo mật)"
        )
    return host


def require_key(key: str | None) -> str:
    if not key or len(key) < 16:
        raise ValueError(f"Cần đặt biến môi trường {KEY_ENV} (tối thiểu 16 ký tự) trước khi chạy dịch vụ token")
    return key


class ApiKeyMiddleware:
    """Middleware ASGI thuần: chặn mọi request HTTP thiếu hoặc sai `X-Bid-Key` (trừ PUBLIC_PATHS)."""

    def __init__(self, app: Any, key: str):
        self.app = app
        self._key = require_key(key).encode()

    async def __call__(self, scope, receive, send):
        if scope.get("type") != "http" or scope.get("path") in PUBLIC_PATHS:
            await self.app(scope, receive, send)
            return
        given = b""
        for name, value in scope.get("headers") or []:
            if name.lower() == KEY_HEADER:
                given = value
                break
        if not hmac.compare_digest(given, self._key):
            body = b'{"detail":"missing or invalid X-Bid-Key"}'
            await send(
                {
                    "type": "http.response.start",
                    "status": 401,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
                }
            )
            await send({"type": "http.response.body", "body": body})
            return
        await self.app(scope, receive, send)


def load_vendor_app(msc_root: Path) -> Any:
    """Nạp `app` FastAPI từ vendor/msc/scripts/msc_token_service.py (không sửa file gốc)."""
    scripts = msc_root / "scripts"
    path = scripts / "msc_token_service.py"
    if not path.is_file():
        raise FileNotFoundError(f"Không thấy {path}; kiểm submodule vendor/msc")
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))  # service import msc_get_tokens cùng thư mục
    spec = importlib.util.spec_from_file_location("msc_token_service", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod.app


def serve(host: str = "127.0.0.1", port: int = DEFAULT_PORT, msc_root: Path | None = None) -> None:
    from bid_core.msc import find_msc_root

    check_loopback(host)
    key = require_key(os.environ.get(KEY_ENV))
    app = ApiKeyMiddleware(load_vendor_app(msc_root or find_msc_root()), key)
    import uvicorn  # cài trên máy người dùng cùng phụ thuộc của msc

    # access_log tắt để không ghi URL/header; dịch vụ không nhận token qua URL nhưng giữ nguyên tắc.
    uvicorn.run(app, host=host, port=port, access_log=False)
