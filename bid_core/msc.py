"""Hạng mục 0.3: lớp bọc `msc_*` quanh các script của `vendor/msc` (repo phongsun01/msc).

Nguyên tắc:
- Không chép code `msc` (chưa có license). Chỉ gọi script của nó qua subprocess, cwd cố định là gốc `msc`.
- Gọi thẳng script con, không qua chuỗi lệnh của `lib/msc_mvp_router.py` (router có nhánh chết và đường
  legacy văng traceback khi phiên hết hạn).
- Mọi kết quả đi qua một phong bì thống nhất `MscResult`:
  `{"ok", "code", "message", "tool", "data", "fetched_at"}`. `code` là `ok`, `login_error`,
  `not_found`, `invalid_args`, `unsupported`, `timeout`, `script_failed`, `msc_missing`.
- Mọi lỗi phiên (thiếu token, trả HTML trang đăng nhập, script chết vì JSON hỏng) quy về `login_error`.
- Token và cookie không bao giờ nằm trong `message`/`data` trả ra: được che bằng `***` trước khi trả.
- Script chạy với cwd = `data/msc/work` (ngoài vendor); watchlist và file xuất cũng nằm trong `data/`,
  nên submodule `vendor/msc` luôn sạch.
- Chỉ đọc muasamcong. Không có công cụ nào tải lên, nộp hay ký HSDT (đã chốt 01/12/2026).

Xác thực: biến môi trường `MSC_SESSION_TOKEN`, `MSC_COOKIE` (như `msc/.env.example`). Script con của
`msc` chỉ đọc os.environ, nên lớp bọc nạp thêm `<repo>/.env` và `<msc>/.env` (không ghi đè, không ghi ra đâu).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT_ENV = "BID_MSC_ROOT"
TOKEN_ENVS = ("MSC_SESSION_TOKEN", "MSC_TOKEN", "BOT2_MSC_TOKEN", "MUASAMCONG_TOKEN")
COOKIE_ENVS = ("MSC_COOKIE", "BOT2_MSC_COOKIE", "MUASAMCONG_COOKIE")
DEFAULT_TIMEOUT = 120
REPO_ROOT = Path(__file__).resolve().parents[1]
WORK_ENV = "BID_MSC_WORKDIR"
DB_ENV = "BID_DB"

IB_RE = re.compile(r"^IB\d{8,}$")
PL_RE = re.compile(r"^PL\d{8,}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
PRICE_TABS = (
    "hang_hoa",
    "thiet_bi_vat_tu_y_te",
    "thuoc_generic",
    "thuoc_biet_duoc_goc",
    "thuoc_duoc_lieu",
    "duoc_lieu",
    "vi_thuoc_co_truyen",
)
LOGIN_MARKERS = (
    "login_error",
    "<html",
    "portal/login",
    "đăng nhập",
    "dang nhap",
    "unauthorized",
    "invalid response format",
    "jsondecodeerror",
    "expecting value",
)
NOT_FOUND_STATUSES = {"not_found"}
INVALID_STATUSES = {
    "invalid_ib",
    "invalid_pl",
    "invalid_args",
    "invalid_code",
    "invalid_tab",
    "invalid_id",
    "ambiguous",
    "ambiguous_unit",
}

_VN_TZ = timezone(timedelta(hours=7))


class MscMissingError(FileNotFoundError):
    """Không tìm thấy mã nguồn msc (submodule chưa clone)."""


@dataclass
class MscResult:
    ok: bool
    code: str
    tool: str
    message: str = ""
    data: Any = None
    fetched_at: str = field(default_factory=lambda: datetime.now(_VN_TZ).isoformat(timespec="seconds"))

    def to_dict(self) -> dict:
        return asdict(self)


# ---------------------------------------------------------------- môi trường


def find_msc_root() -> Path:
    """Gốc msc: biến `BID_MSC_ROOT`, mặc định `vendor/msc` của repo này."""
    env = os.environ.get(ROOT_ENV)
    root = Path(env) if env else Path(__file__).resolve().parents[1] / "vendor" / "msc"
    if not (root / "scripts").is_dir():
        raise MscMissingError(
            f"Không thấy msc ở {root}. Chạy `git submodule update --init vendor/msc` hoặc đặt {ROOT_ENV}."
        )
    return root


def work_dir() -> Path:
    """Thư mục làm việc (cwd) cho script msc, nằm NGOÀI vendor để submodule luôn sạch.

    Một số script msc đọc/ghi đường dẫn tương đối theo cwd (./memory/msc-unit-map.json).
    """
    d = Path(os.environ.get(WORK_ENV) or REPO_ROOT / "data" / "msc" / "work")
    d.mkdir(parents=True, exist_ok=True)
    return d


def _dotenv_values(paths: Sequence[Path]) -> dict[str, str]:
    """Đọc biến MSC_*/MUASAMCONG_*/BOT2_MSC_* từ .env (không ghi đè biến môi trường đã có).

    Script con của msc chỉ đọc os.environ, nên lớp bọc nạp .env thay chúng.
    """
    wanted = set(TOKEN_ENVS) | set(COOKIE_ENVS)
    out: dict[str, str] = {}
    for p in paths:
        if not p.is_file():
            continue
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            k, sep, v = line.strip().partition("=")
            k = k.removeprefix("export ").strip()
            if sep and k in wanted and k not in out:
                out[k] = v.strip().strip('"').strip("'")
    return out


def load_env(msc_root: Path | None = None) -> None:
    """Nạp token/cookie từ `<repo>/.env` rồi `<msc>/.env` vào os.environ nếu chưa có."""
    paths = [REPO_ROOT / ".env"]
    if msc_root:
        paths.append(msc_root / ".env")
    for k, v in _dotenv_values(paths).items():
        if v and not os.environ.get(k):
            os.environ[k] = v


def _first_env(names: Sequence[str]) -> str:
    for n in names:
        v = os.environ.get(n)
        if v:
            return v
    return ""


def _secrets() -> list[str]:
    vals = [os.environ.get(n, "") for n in (*TOKEN_ENVS, *COOKIE_ENVS)]
    out: set[str] = set()
    for v in vals:
        if len(v) >= 6:
            out.add(v)
            # cookie dạng "a=b; c=d": che cả từng giá trị
            for part in v.split(";"):
                _, _, val = part.partition("=")
                if len(val.strip()) >= 6:
                    out.add(val.strip())
    return sorted(out, key=len, reverse=True)


_TOKEN_IN_URL = re.compile(r"(token=)[^&\s\"']+", re.IGNORECASE)
_BEARER = re.compile(r"(bearer\s+)[A-Za-z0-9._\-]+", re.IGNORECASE)


def redact(obj: Any, secrets: Sequence[str] | None = None) -> Any:
    """Che token/cookie trong chuỗi, dict, list (đệ quy)."""
    secrets = _secrets() if secrets is None else secrets
    if isinstance(obj, str):
        for s in secrets:
            obj = obj.replace(s, "***")
        obj = _TOKEN_IN_URL.sub(r"\1***", obj)
        return _BEARER.sub(r"\1***", obj)
    if isinstance(obj, dict):
        return {k: redact(v, secrets) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact(v, secrets) for v in obj]
    return obj


# ---------------------------------------------------------------- chạy script


def _looks_like_login_error(text: str) -> bool:
    t = text.lower()
    return any(m in t for m in LOGIN_MARKERS)


def _classify(payload: Any) -> tuple[str, str]:
    """Từ JSON của script → (code, message)."""
    if not isinstance(payload, dict):
        return "ok", ""
    status = str(payload.get("status") or "ok").lower()
    err = payload.get("error")
    if isinstance(err, dict):
        ecode = str(err.get("code") or "").lower()
        if ecode:
            status = ecode
        msg = str(err.get("message") or "")
    else:
        msg = str(err or payload.get("message") or "")
    if status in ("ok", "success"):
        return "ok", ""
    if status == "login_error":
        return "login_error", msg or "Phiên đăng nhập muasamcong hết hạn hoặc thiếu token/cookie"
    if status in NOT_FOUND_STATUSES:
        return "not_found", msg or "Không có kết quả"
    if status in INVALID_STATUSES:
        return "invalid_args", msg or status
    if status in ("api_timeout", "timeout"):
        return "timeout", msg or "Hết thời gian chờ muasamcong"
    if status == "multiple":
        return "ok", "Có nhiều kết quả khớp"
    if status == "unsupported_detail_api":
        return "unsupported", msg or "Muasamcong không có API chi tiết cho mã này"
    return "script_failed", msg or status


def run_script(
    tool: str,
    script: str,
    args: Sequence[str],
    *,
    timeout: int = DEFAULT_TIMEOUT,
    msc_root: Path | None = None,
    runner=subprocess.run,
) -> MscResult:
    """Chạy `scripts/<script>` của msc, trả MscResult đã che bí mật.

    `runner` thay được trong test (mặc định subprocess.run).
    """
    try:
        root = msc_root or find_msc_root()
    except MscMissingError as e:
        return MscResult(False, "msc_missing", tool, str(e))
    path = root / "scripts" / script
    if not path.is_file():
        return MscResult(False, "msc_missing", tool, f"Không thấy script {script} trong msc")
    load_env(root)
    env = dict(os.environ)
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        proc = runner(
            [sys.executable, str(path), *args],
            cwd=str(work_dir()),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return MscResult(False, "timeout", tool, f"{script} chạy quá {timeout} giây")
    out = (proc.stdout or "").strip()
    err = (proc.stderr or "").strip()
    payload: Any = None
    if out:
        try:
            payload = json.loads(out)
        except json.JSONDecodeError:
            # một số script in log trước JSON: thử dòng cuối
            last = out.splitlines()[-1]
            try:
                payload = json.loads(last)
            except json.JSONDecodeError:
                payload = None
    if payload is None:
        text = f"{err}\n{out}"
        if _looks_like_login_error(text):
            return MscResult(
                False,
                "login_error",
                tool,
                redact("Muasamcong không trả JSON (thường do phiên hết hạn). Đăng nhập lại rồi chạy msc_status."),
                data={"stderr_tail": redact(err[-500:])},
            )
        return MscResult(False, "script_failed", tool, redact((err or out or "script_error")[-500:]))
    code, msg = _classify(payload)
    if proc.returncode != 0 and code == "ok":
        code, msg = "script_failed", f"{script} thoát mã {proc.returncode}"
    return MscResult(code == "ok", code, tool, redact(msg), data=redact(payload))


def _bad(tool: str, msg: str) -> MscResult:
    return MscResult(False, "invalid_args", tool, msg)


def _norm_code(code: str | None) -> str:
    return (code or "").strip().upper()


# ---------------------------------------------------------------- công cụ


def msc_status(*, runner=subprocess.run, msc_root: Path | None = None) -> MscResult:
    """Kiểm phiên muasamcong: có token/cookie không và thăm dò số TBMT hôm nay."""
    token = bool(_first_env(TOKEN_ENVS))
    cookie = bool(_first_env(COOKIE_ENVS))
    info = {"token_present": token, "cookie_present": cookie, "login_ok": False}
    if not token:
        return MscResult(False, "login_error", "msc_status", "Chưa có MSC_SESSION_TOKEN", data=info)
    r = run_script(
        "msc_status",
        "msc_hidden_api_counts.py",
        ["--noti", "tbmt", "--date", "today"],
        timeout=60,
        runner=runner,
        msc_root=msc_root,
    )
    info["login_ok"] = r.ok
    info["probe"] = r.data
    r.data = info
    return r


def msc_tbmt(
    code: str | None = None,
    unit: str | None = None,
    n: int = 5,
    detail: bool = False,
    *,
    runner=subprocess.run,
    msc_root: Path | None = None,
) -> MscResult:
    """TBMT theo mã IB (kèm chi tiết, biên bản mở thầu, kết quả nếu `detail`) hoặc n TBMT mới của một đơn vị."""
    kw = {"runner": runner, "msc_root": msc_root}
    code = _norm_code(code)
    if code:
        if not IB_RE.match(code):
            return _bad("msc_tbmt", f"Mã TBMT phải dạng IB + ≥ 8 chữ số, nhận {code!r}")
        if detail:
            return run_script("msc_tbmt", "msc_tbmt_detail.py", ["--ib", code], **kw)
        return run_script("msc_tbmt", "msc_ib_lookup.py", ["--ib", code], **kw)
    if unit and unit.strip():
        if not 1 <= n <= 100:
            return _bad("msc_tbmt", "n phải từ 1 đến 100")
        return run_script("msc_tbmt", "msc_tbmt_precise.py", [unit.strip(), "-n", str(n)], **kw)
    return _bad("msc_tbmt", "Cần mã IB hoặc tên đơn vị")


def msc_khlcnt(
    code: str | None = None,
    unit: str | None = None,
    n: int = 5,
    date_from: str | None = None,
    date_to: str | None = None,
    detail: bool = False,
    *,
    runner=subprocess.run,
    msc_root: Path | None = None,
) -> MscResult:
    """KHLCNT theo mã PL (kèm chi tiết nếu `detail`) hoặc n KHLCNT mới của một đơn vị."""
    kw = {"runner": runner, "msc_root": msc_root}
    code = _norm_code(code)
    if code:
        if not PL_RE.match(code):
            return _bad("msc_khlcnt", f"Mã KHLCNT phải dạng PL + ≥ 8 chữ số, nhận {code!r}")
        if detail:
            return run_script("msc_khlcnt", "msc_khlcnt_detail.py", ["--pl", code], **kw)
        return run_script("msc_khlcnt", "msc_pl_lookup.py", ["--pl", code], **kw)
    if unit and unit.strip():
        if not 1 <= n <= 100:
            return _bad("msc_khlcnt", "n phải từ 1 đến 100")
        args = [unit.strip(), "-n", str(n)]
        for flag, val in (("--date-from", date_from), ("--date-to", date_to)):
            if val:
                if not DATE_RE.match(val):
                    return _bad("msc_khlcnt", f"{flag} phải dạng YYYY-MM-DD")
                args += [flag, val]
        return run_script("msc_khlcnt", "msc_kh_precise.py", args, **kw)
    return _bad("msc_khlcnt", "Cần mã PL hoặc tên đơn vị")


def msc_price(
    keyword: str,
    tab: str = "thiet_bi_vat_tu_y_te",
    keyword_not: str | None = None,
    page_size: int = 20,
    page: int = 0,
    *,
    runner=subprocess.run,
    msc_root: Path | None = None,
) -> MscResult:
    """Tra giá trúng thầu theo từ khóa (mặc định nhóm thiết bị, vật tư y tế)."""
    if not keyword or not keyword.strip():
        return _bad("msc_price", "Cần từ khóa")
    if tab not in PRICE_TABS:
        return _bad("msc_price", f"tab phải thuộc {', '.join(PRICE_TABS)}")
    if not 1 <= page_size <= 100 or page < 0:
        return _bad("msc_price", "page_size từ 1 đến 100, page ≥ 0")
    args = ["--tab", tab, "--keyword", keyword.strip(), "--page-size", str(page_size), "--page", str(page)]
    if keyword_not:
        args += ["--keyword-not", keyword_not]
    return run_script("msc_price", "msc_bid_pricing_search.py", args, runner=runner, msc_root=msc_root)


WATCHLIST_ACTIONS = ("list", "add", "remove")

# Watchlist giữ trong SQLite của bid_core, KHÔNG dùng vendor/msc/data/msc.sqlite3 (file được commit trong
# submodule; ghi vào đó làm submodule bẩn).
_WATCHLIST_DDL = """
CREATE TABLE IF NOT EXISTS msc_theo_doi (
    id       TEXT PRIMARY KEY,          -- mã/ID đơn vị trên muasamcong (chữ thường)
    ten      TEXT NOT NULL DEFAULT '',
    them_luc TEXT NOT NULL DEFAULT (datetime('now'))
)
"""


def _db_path() -> Path:
    return Path(os.environ.get(DB_ENV) or REPO_ROOT / "data" / "bid.sqlite3")


def msc_watchlist(
    action: str = "list",
    unit_id: str | None = None,
    name: str | None = None,
    *,
    db_path: str | Path | None = None,
) -> MscResult:
    """Danh sách đơn vị (chủ đầu tư) theo dõi: list / add / remove. Lưu ở SQLite của bid_core."""
    from bid_core.db import connect

    tool = "msc_watchlist"
    if action not in WATCHLIST_ACTIONS:
        return _bad(tool, f"action phải thuộc {WATCHLIST_ACTIONS}")
    uid = (unit_id or "").strip().lower()
    if action != "list" and not uid:
        return _bad(tool, f"{action} cần unit_id")
    path = Path(db_path) if db_path else _db_path()
    if str(path) != ":memory:":
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = connect(path)
    try:
        conn.execute(_WATCHLIST_DDL)
        msg = ""
        if action == "add":
            cur = conn.execute(
                "INSERT OR IGNORE INTO msc_theo_doi(id, ten) VALUES (?, ?)", (uid, (name or "").strip())
            )
            msg = "Đã thêm" if cur.rowcount else "Đã có trong danh sách"
        elif action == "remove":
            cur = conn.execute("DELETE FROM msc_theo_doi WHERE id = ?", (uid,))
            if not cur.rowcount:
                conn.commit()
                return MscResult(False, "not_found", tool, f"Không có {uid} trong danh sách")
            msg = "Đã xóa"
        conn.commit()
        rows = conn.execute("SELECT id, ten, them_luc FROM msc_theo_doi ORDER BY them_luc, id").fetchall()
    finally:
        conn.close()
    units = [{"id": r[0], "ten": r[1], "them_luc": r[2]} for r in rows]
    return MscResult(True, "ok", tool, msg, data={"count": len(units), "units": units})


def msc_export(
    code: str,
    out_root: str | Path | None = None,
    *,
    runner=subprocess.run,
    msc_root: Path | None = None,
) -> MscResult:
    """Xuất báo cáo Markdown của một mã IB hoặc PL (mặc định `data/msc/exports/`, không commit).

    Gọi thẳng msc_expt_tbmt.py / msc_exp_khlcnt.py với --out-root, không qua msc_exp_unified.py
    (unified không nhận --out-root nên luôn ghi vào vendor/msc/reports).
    """
    code = _norm_code(code)
    if IB_RE.match(code):
        script, flag, sub = "msc_expt_tbmt.py", "--ib", "tbmt"
    elif PL_RE.match(code):
        script, flag, sub = "msc_exp_khlcnt.py", "--pl", "khlcnt"
    else:
        return _bad("msc_export", f"Mã phải dạng IB… hoặc PL…, nhận {code!r}")
    out = Path(out_root) if out_root else REPO_ROOT / "data" / "msc" / "exports" / sub
    out.mkdir(parents=True, exist_ok=True)
    return run_script(
        "msc_export", script, [flag, code, "--out-root", str(out)], timeout=300, runner=runner, msc_root=msc_root
    )


TOOLS = {
    "msc_status": msc_status,
    "msc_tbmt": msc_tbmt,
    "msc_khlcnt": msc_khlcnt,
    "msc_price": msc_price,
    "msc_watchlist": msc_watchlist,
    "msc_export": msc_export,
}
