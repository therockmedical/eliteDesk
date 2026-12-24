"""Tra cứu muasamcong qua trình duyệt của người dùng (thay lớp bọc API ẩn của `vendor/msc`).

Quyết định 02/12/2026: KHÔNG dùng các script tra cứu/lấy token của `msc` vì chúng lách cơ chế chặn bot
của cổng (Chrome ẩn giả User-Agent, tắt cờ automation, dùng lại token reCAPTCHA Enterprise ở `?token=`).

Mô hình mới:
- Người dùng tự đăng nhập muasamcong.mof.gov.vn trên Chrome của họ. Agent (Claude in Chrome) mở trang,
  đọc nội dung như người dùng đọc, theo nhịp thao tác bình thường; không gọi API nội bộ, không quét hàng loạt.
- Module này chỉ làm phần tất định: kiểm mã, lưu kết quả tra cứu kèm URL nguồn + thời điểm đọc
  (spec 3.4.1.2, quy tắc 9 CLAUDE.md), và danh sách chủ đầu tư theo dõi trong SQLite của bid_core.
Quy trình cho skill: `references/tra-cuu-muasamcong.md`.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from bid_core.paths import bid_home

DB_ENV = "BID_DB"
HSMT_ENV = "BID_HSMT_DIR"
DATA_ENV = "BID_DATA_DIR"
IB_RE = re.compile(r"^IB\d{8,}$")
PL_RE = re.compile(r"^PL\d{8,}$")
ALLOWED_HOSTS = ("muasamcong.mof.gov.vn", "muasamcong.mpi.gov.vn")
LOAI_THEO_MA = {
    "tbmt": IB_RE,
    "bien_ban_mo_thau": IB_RE,
    "kqlcnt": IB_RE,
    "khlcnt": PL_RE,
}
LOAI = (*LOAI_THEO_MA, "gia")
_VN_TZ = timezone(timedelta(hours=7))


@dataclass
class Result:
    ok: bool
    code: str  # ok | invalid_args | not_found
    tool: str
    message: str = ""
    data: Any = None
    canh_bao: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _now() -> str:
    return datetime.now(_VN_TZ).isoformat(timespec="seconds")


def _bad(tool: str, msg: str) -> Result:
    return Result(False, "invalid_args", tool, msg)


def _hsmt_root() -> Path:
    return Path(os.environ.get(HSMT_ENV) or bid_home() / "HSMT-HSDT")


def _data_root() -> Path:
    return Path(os.environ.get(DATA_ENV) or bid_home() / "data")


def db_mac_dinh() -> Path:
    """CSDL SQLite mặc định của bid_core: $BID_DB hoặc data/bid.sqlite3 (tạo thư mục nếu chưa có)."""
    path = Path(os.environ.get(DB_ENV) or _data_root() / "bid.sqlite3")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def _slug(s: str) -> str:
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^0-9a-zA-Z]+", "-", s.lower()).strip("-")[:60] or "x"


def msc_luu_tra_cuu(loai: str, ma: str, du_lieu: dict | list, url: str) -> Result:
    """Lưu kết quả đọc từ một trang muasamcong (agent đọc bằng trình duyệt) kèm URL + thời điểm.

    - loai `tbmt` | `bien_ban_mo_thau` | `kqlcnt`: `ma` = IB…, lưu vào `HSMT-HSDT/<IB>/tra_cuu.json`.
    - loai `khlcnt`: `ma` = PL…, lưu vào `data/tra_cuu/khlcnt/<PL>.json`.
    - loai `gia`: `ma` = từ khóa tra giá, lưu vào `data/tra_cuu/gia/<ngày>_<từ khóa>.json`.
    Mỗi lần lưu là một bản ghi mới (chỉ ghi thêm), để thấy được thay đổi giữa các lần đọc.
    """
    tool = "msc_luu_tra_cuu"
    if loai not in LOAI:
        return _bad(tool, f"loai phải thuộc {', '.join(LOAI)}")
    u = urlparse(url or "")
    if u.scheme not in ("https", "http") or u.hostname not in ALLOWED_HOSTS:
        return _bad(tool, f"url phải là trang muasamcong ({', '.join(ALLOWED_HOSTS)}), nhận {url!r}")
    if not du_lieu:
        return _bad(tool, "du_lieu trống: không lưu bản ghi rỗng")
    ma = (ma or "").strip()
    if loai in LOAI_THEO_MA:
        ma = re.sub(r"\s+", "", ma).upper()
        if not LOAI_THEO_MA[loai].match(ma):
            return _bad(tool, f"Mã không hợp lệ cho loại {loai}: {ma!r}")
    elif not ma:
        return _bad(tool, "Cần từ khóa tra giá")
    if loai in ("tbmt", "bien_ban_mo_thau", "kqlcnt"):
        path = _hsmt_root() / ma / "tra_cuu.json"
    elif loai == "khlcnt":
        path = _data_root() / "tra_cuu" / "khlcnt" / f"{ma}.json"
    else:
        path = _data_root() / "tra_cuu" / "gia" / f"{datetime.now(_VN_TZ):%Y-%m-%d}_{_slug(ma)}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    warns: list[str] = []
    doc: dict = {"ma": ma, "ban_ghi": []}
    if path.exists():
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            bak = path.with_suffix(f".hong-{datetime.now(_VN_TZ):%Y%m%d%H%M%S}.json")
            path.rename(bak)
            warns.append(f"File cũ hỏng, đã đổi tên thành {bak.name}")
            doc = {"ma": ma, "ban_ghi": []}
    rec = {"loai": loai, "url": url, "doc_luc": _now(), "nguon": "trinh_duyet_nguoi_dung", "du_lieu": du_lieu}
    doc.setdefault("ban_ghi", []).append(rec)
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    return Result(True, "ok", tool, f"Đã lưu vào {path}", data={"file": str(path), "so_ban_ghi": len(doc["ban_ghi"])},
                  canh_bao=warns)


WATCHLIST_ACTIONS = ("list", "add", "remove")
_WATCHLIST_DDL = """
CREATE TABLE IF NOT EXISTS msc_theo_doi (
    id       TEXT PRIMARY KEY,          -- mã/ID đơn vị trên muasamcong (chữ thường)
    ten      TEXT NOT NULL DEFAULT '',
    them_luc TEXT NOT NULL DEFAULT (datetime('now'))
)
"""


def msc_watchlist(
    action: str = "list", unit_id: str | None = None, name: str | None = None, *, db_path: str | Path | None = None
) -> Result:
    """Danh sách chủ đầu tư theo dõi: list / add / remove. Lưu ở SQLite của bid_core (`data/bid.sqlite3`)."""
    from bid_core.db import connect

    tool = "msc_watchlist"
    if action not in WATCHLIST_ACTIONS:
        return _bad(tool, f"action phải thuộc {WATCHLIST_ACTIONS}")
    uid = (unit_id or "").strip().lower()
    if action != "list" and not uid:
        return _bad(tool, f"{action} cần unit_id")
    path = Path(db_path or os.environ.get(DB_ENV) or _data_root() / "bid.sqlite3")
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = connect(path)
    try:
        conn.execute(_WATCHLIST_DDL)
        msg = ""
        if action == "add":
            cur = conn.execute("INSERT OR IGNORE INTO msc_theo_doi(id, ten) VALUES (?, ?)", (uid, (name or "").strip()))
            msg = "Đã thêm" if cur.rowcount else "Đã có trong danh sách"
        elif action == "remove":
            cur = conn.execute("DELETE FROM msc_theo_doi WHERE id = ?", (uid,))
            if not cur.rowcount:
                return Result(False, "not_found", tool, f"Không có {uid} trong danh sách")
            msg = "Đã xóa"
        conn.commit()
        rows = conn.execute("SELECT id, ten, them_luc FROM msc_theo_doi ORDER BY them_luc, id").fetchall()
    finally:
        conn.close()
    units = [{"id": r[0], "ten": r[1], "them_luc": r[2]} for r in rows]
    return Result(True, "ok", tool, msg, data={"count": len(units), "units": units})
