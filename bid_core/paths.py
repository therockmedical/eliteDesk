"""Thư mục dữ liệu của bid_core (P.2, plan v1.5).

Khi chạy từ plugin, mã nằm trong thư mục cache của plugin (bị thay mỗi lần cập nhật), nên dữ liệu
(`HSMT-HSDT/`, `data/`, SQLite) và law-wiki phải nằm ngoài: chỉ ra bằng biến môi trường `BID_HOME`.
Không đặt `BID_HOME` thì dùng gốc repo (khi phát triển trong bản clone).
"""

from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
HOME_ENV = "BID_HOME"
LAW_WIKI_ENV = "BID_LAW_WIKI_DIR"
LAW_WIKI_REL = Path("vendor") / "law-wiki-bidding-v2"


def bid_home() -> Path:
    env = os.environ.get(HOME_ENV)
    return Path(env) if env else REPO_ROOT


def law_wiki_dir() -> Path:
    """$BID_LAW_WIKI_DIR, không thì `<BID_HOME>/vendor/law-wiki-bidding-v2` nếu có, cuối cùng bản trong repo."""
    env = os.environ.get(LAW_WIKI_ENV)
    if env:
        return Path(env)
    o_home = bid_home() / LAW_WIKI_REL
    return o_home if o_home.is_dir() else REPO_ROOT / LAW_WIKI_REL


def canh_bao_moi_truong() -> list[str]:
    """Cảnh báo cấu hình (dùng chung cho MCP `bid_status` và CLI `bid status`)."""
    canh_bao = []
    if not os.environ.get(HOME_ENV):
        canh_bao.append("Chưa đặt BID_HOME: dữ liệu ghi vào thư mục mã nguồn. Khi chạy từ plugin, đặt BID_HOME "
                        "trỏ tới thư mục làm việc (vd E:\\bidding-AI-assist) rồi mở lại Claude Code.")
    if not law_wiki_dir().is_dir():
        canh_bao.append(f"Không thấy law-wiki ở {law_wiki_dir()}: đặt BID_LAW_WIKI_DIR, công cụ law_* chưa dùng được.")
    return canh_bao
