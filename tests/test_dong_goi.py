"""Đóng gói plugin và dữ liệu đã lưu trong repo."""

import json
import tomllib
from pathlib import Path

import jsonschema

from bid_core import __version__

ROOT = Path(__file__).resolve().parents[1]


def _doc(p: str) -> str:
    return (ROOT / p).read_text(encoding="utf-8")


def test_phien_ban_dong_bo():
    """Tăng phiên bản plugin thì sửa cả 3 chỗ rồi chạy `uv lock`."""
    plugin = json.loads(_doc(".claude-plugin/plugin.json"))["version"]
    lock = next(p["version"] for p in tomllib.loads(_doc("uv.lock"))["package"] if p["name"] == "bid-assistant")
    assert plugin == __version__ == tomllib.loads(_doc("pyproject.toml"))["project"]["version"] == lock


def test_mcp_khong_tu_giai_lai_phu_thuoc():
    assert "--frozen" in json.loads(_doc(".claude-plugin/plugin.json"))["mcpServers"]["sidecar-doc"]["args"]


def test_ket_qua_trich_da_luu_dung_schema():
    v = jsonschema.Draft202012Validator(json.loads(_doc("references/hsmt_extract.schema.json")))
    files = sorted((ROOT / "eval" / "trich").glob("*/llm/*.json"))
    assert files
    for f in files:
        loi = [e.message for e in v.iter_errors(json.loads(f.read_text(encoding="utf-8")))]
        assert not loi, f"{f}: {loi[:3]}"
