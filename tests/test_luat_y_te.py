"""0.8: văn bản chuyên ngành y tế (VBHN NĐ 98/2021, Luật 91/2025) dựng từ lớp chữ PDF."""

import importlib.util
from pathlib import Path

import pytest

from bid_core.paths import law_wiki_dir

ROOT = Path(__file__).resolve().parents[1]
THU_MUC = ROOT / "references" / "luat-y-te"


def _script():
    spec = importlib.util.spec_from_file_location("luat_y_te_md", ROOT / "scripts" / "luat_y_te_md.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_markdown_khop_ban_dung_lai():
    """File .md trong repo đúng là kết quả chạy script trên file .txt (không sửa tay)."""
    m = _script()
    md, sot = m.vbhn_sang_md((THU_MUC / "08-vbhn-byt-2026.txt").read_text(encoding="utf-8"))
    assert md == (THU_MUC / "nd-98-2021-vbhn-08-2026.md").read_text(encoding="utf-8")
    assert len(sot) <= 2  # số chú thích không định vị được trong thân (ghi cảnh báo)
    luat = m.cong_bao_sang_md((THU_MUC / "luat-91-2025-qh15.txt").read_text(encoding="utf-8"))
    assert luat == (THU_MUC / "luat-91-2025.md").read_text(encoding="utf-8")


def test_bo_so_chu_thich_dinh_chu():
    m = _script()
    than = "Điều 44. Niêm yết giá thiết bị y tế424425\n1.426 Tổ chức\nthiết bị y tế\n16;"
    out, sot = m._bo_so_chu_thich(than, [424, 425, 426, 16], {425})
    assert sot == []
    assert out == "Điều 44. Niêm yết giá thiết bị y tế[[425]](#footnote-425)\n1. Tổ chức\nthiết bị y tế\n;"


@pytest.fixture
def tra():
    if not (law_wiki_dir() / "wiki").is_dir():
        pytest.skip("chưa có submodule law-wiki")
    from bid_core.law.tra_cuu import get_article

    return get_article


def test_nd98_dieu_trong_tam(tra):
    d4 = tra("NĐ 98/2021", 4)
    assert d4["trang_thai"] == "active" and "loại D là thiết bị y tế có mức độ rủi ro cao" in d4["nguyen_van"]
    k2 = tra("98/2021/NĐ-CP", 21, 2)
    assert k2["nguyen_van"].startswith("2. Chủ sở hữu số lưu hành")
    assert any("07/2023/NĐ-CP" in x for x in k2["chu_thich_sua_doi"])
    d44 = tra("Nghị định 98/2021", 44)
    assert "Cổng thông tin điện tử của Bộ Y tế" in d44["nguyen_van"]
    assert "85/2024/NĐ-CP" in " ".join(tra("NĐ 98/2021", 45)["chu_thich_sua_doi"])


def test_luat_91(tra):
    a = tra("Luật Bảo vệ dữ liệu cá nhân", 2, 3)
    assert a["trang_thai"] == "active" and "Dữ liệu cá nhân nhạy cảm" in a["nguyen_van"]
