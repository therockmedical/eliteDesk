"""Mở/khởi tạo SQLite theo schema v0.1 (project-docs/schema)."""

from __future__ import annotations

import re
import sqlite3
from importlib import resources
from pathlib import Path


def schema_sql() -> str:
    return resources.files("bid_core").joinpath("schema.sql").read_text(encoding="utf-8")


def connect(path: str | Path = ":memory:") -> sqlite3.Connection:
    """Mở CSDL; tạo bảng nếu CSDL mới."""
    conn = sqlite3.connect(str(path))
    conn.execute("PRAGMA foreign_keys = ON")
    has_tables = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='goi_thau'"
    ).fetchone()
    if not has_tables:
        conn.executescript(schema_sql())
    elif not conn.execute("SELECT 1 FROM sqlite_master WHERE type='trigger' AND name='cau_hinh_khong_xoa'").fetchone():
        # CSDL tạo trước 24/12/2026 chưa có trigger này
        conn.execute(re.search(r"CREATE TRIGGER cau_hinh_khong_xoa.*?END;", schema_sql(), re.DOTALL).group())
    return conn
