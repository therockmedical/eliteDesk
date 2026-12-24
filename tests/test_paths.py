"""P.2: dữ liệu và law-wiki nằm ngoài thư mục plugin, chỉ ra bằng BID_HOME / BID_LAW_WIKI_DIR."""

import json
from pathlib import Path

from bid_core import hsmt_import, muasamcong
from bid_core.paths import REPO_ROOT, bid_home, law_wiki_dir


def test_mac_dinh_la_goc_repo(monkeypatch):
    for k in ("BID_HOME", "BID_LAW_WIKI_DIR", "BID_HSMT_DIR", "BID_DATA_DIR", "BID_DB"):
        monkeypatch.delenv(k, raising=False)
    assert bid_home() == REPO_ROOT
    assert hsmt_import.hsmt_root() == REPO_ROOT / "HSMT-HSDT"


def test_bid_home_doi_cho_du_lieu(monkeypatch, tmp_path):
    for k in ("BID_LAW_WIKI_DIR", "BID_HSMT_DIR", "BID_DATA_DIR", "BID_DB"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("BID_HOME", str(tmp_path))
    assert hsmt_import.hsmt_root() == tmp_path / "HSMT-HSDT"
    assert muasamcong.db_mac_dinh() == tmp_path / "data" / "bid.sqlite3"
    # Chưa có law-wiki trong BID_HOME thì dùng bản trong repo
    assert law_wiki_dir() == REPO_ROOT / "vendor" / "law-wiki-bidding-v2"
    (tmp_path / "vendor" / "law-wiki-bidding-v2").mkdir(parents=True)
    assert law_wiki_dir() == tmp_path / "vendor" / "law-wiki-bidding-v2"
    monkeypatch.setenv("BID_LAW_WIKI_DIR", str(tmp_path / "lw"))
    assert law_wiki_dir() == tmp_path / "lw"


def test_plugin_manifest():
    root = Path(__file__).resolve().parents[1]
    plugin = json.loads((root / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    market = json.loads((root / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    assert plugin["name"] == market["plugins"][0]["name"] == "bid-assistant"
    assert "sidecar-doc" in plugin["mcpServers"]
    for skill in ("bid-assistant", "hsmt-analyze", "tskt-dap-ung"):
        assert (root / "skills" / skill / "SKILL.md").is_file()
