"""Hạng mục 0.5/0.6: tách Điều và tra luật trên 20 Điều mẫu (eval/golden/law_20_dieu_mau.json)."""

import json
from pathlib import Path

import pytest

from bid_core.law.corpus import law_wiki_dir, resolve_van_ban, split_articles

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = json.loads((ROOT / "eval/golden/law_20_dieu_mau.json").read_text(encoding="utf-8"))

needs_wiki = pytest.mark.skipif(
    not (law_wiki_dir() / "wiki").is_dir(), reason="chưa init submodule vendor/law-wiki-bidding-v2"
)


def test_golden_du_20_dieu():
    assert len(GOLDEN["dieu"]) == 20


@pytest.mark.parametrize("ref,expected", [
    ("nd-214-2025", "nd-214-2025"), ("214/2025/NĐ-CP", "nd-214-2025"), ("NĐ 214/2025", "nd-214-2025"),
    ("Nghị định 349/2026/NĐ-CP", "nd-349-2026"), ("TT 79/2025", "tt-79-2025"), ("134/2026/TT-BTC", "tt-134-2026"),
])
def test_resolve_van_ban(ref, expected):
    assert resolve_van_ban(ref).id == expected


def test_split_bo_dieu_trong_ngoac_va_callout():
    lines = [
        "**Điều 1. Sửa khoản 2 Điều 9**",
        "1\\. Sửa đổi khoản 2 như sau:",
        '"2. Nội dung mới',
        "a) điểm trong ngoặc",
        '“**Điều 4. Mức thu**',
        'hết".',
        "> [!NOTE]",
        "> chú thích law-wiki",
        "**Điều 2. Hiệu lực**",
        "1. Có hiệu lực.",
        "**Chương II**",
        "| ***Nơi nhận:*** |",
    ]
    text = "\n".join(lines)
    arts = split_articles(text, "x", "f.md")
    assert [a.so for a in arts] == ["1", "2"]
    assert list(arts[0].khoan) == ["1"] and arts[0].khoan["1"].diem == {}
    assert "chú thích" not in arts[0].nguyen_van
    assert arts[1].nguyen_van == "1. Có hiệu lực."


@needs_wiki
def test_so_dieu_moi_van_ban():
    from bid_core.law.corpus import load_kho

    kho = load_kho()
    assert [len(kho.list(v)) for v in ("nd-214-2025", "nd-349-2026", "tt-79-2025", "tt-134-2026")] == [146, 28, 35, 7]


@needs_wiki
@pytest.mark.parametrize("row", GOLDEN["dieu"], ids=lambda r: f"{r['van_ban']}-d{r['dieu']}-k{r['khoan']}")
def test_20_dieu_mau(row):
    from bid_core.law.tra_cuu import get_article

    r = get_article(row["van_ban"], row["dieu"], row["khoan"])
    assert r["tieu_de"] == row["tieu_de"]
    assert r["trang_thai"] == row["trang_thai"]
    assert [f"{x['van_ban']}:{x['dieu']}" for x in r["sua_doi"]] == row["sua_doi_boi"]
    lines = r["nguyen_van"].splitlines()
    assert lines[0].startswith(row["bat_dau"]) and lines[-1].endswith(row["ket_thuc"])
    assert "[!NOTE]" not in r["nguyen_van"] and "Nơi nhận" not in r["nguyen_van"]
    assert r["nguon"]["repo"] == "phongsun01/law-wiki-bidding-v2"


@needs_wiki
def test_dieu_79_da_sua_kem_nguyen_van_sua_doi():
    from bid_core.law.tra_cuu import get_article

    r = get_article("NĐ 214/2025", 79, 3)
    assert r["khoan_trang_thai"] == "bi_sua"
    sd = r["nguyen_van_sua_doi"]
    assert sd[0]["trich_dan"] == "Điều 5 NĐ 349/2026" and sd[0]["khoan"] == ["2"]
    assert "Sửa đổi, bổ sung khoản 3" in sd[0]["nguyen_van"]
    assert any("Điều 5 NĐ 349/2026" in c for c in r["canh_bao"])


@needs_wiki
def test_dieu_26_chua_sua():
    from bid_core.law.tra_cuu import check_status

    r = check_status("nd-214-2025", 26, 9)
    assert r["trang_thai"] == "active" and r["sua_doi"] == []


@needs_wiki
def test_chuyen_tiep_va_het_hieu_luc():
    from bid_core.law.tra_cuu import check_status

    r = check_status("nd-214-2025", 78, ngay="2026-08-01")
    assert any("chuyển tiếp" in c for c in r["canh_bao"])
    r = check_status("TT 80/2025", 1)
    assert r["trang_thai"] == "superseded" and r["thay_the_boi"]["id"] == "tt-134-2026"


@needs_wiki
def test_verify_quote():
    from bid_core.law.tra_cuu import verify_quote

    q = "hồ sơ mời thầu không được nêu yêu cầu về nhãn hiệu, xuất xứ cụ thể của hàng hóa"
    assert verify_quote("nd-214-2025", 26, q, khoan=9)["khop"] is True
    sai = "hồ sơ mời thầu được nêu yêu cầu về nhãn hiệu cụ thể của hàng hóa"
    assert verify_quote("nd-214-2025", 26, sai, khoan=9)["khop"] is False
    r = verify_quote("nd-214-2025", 79, "chủ đầu tư không bắt buộc phải thẩm định hồ sơ yêu cầu", khoan=3)
    assert r["khop_voi"] in ("goc", "sua_doi")
