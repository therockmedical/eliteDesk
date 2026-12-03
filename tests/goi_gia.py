"""Dựng `GoiDaParse` trong bộ nhớ cho test (không cần thư mục `_parsed/`)."""

from pathlib import Path

from bid_core.extract.goi import GoiDaParse, Khoi


def goi_gia(khoi: list[tuple], summary: dict | None = None, chunks: dict | None = None) -> GoiDaParse:
    """khoi: (block_id, văn bản) hoặc (block_id, văn bản, trang)."""
    ds = []
    for x in khoi:
        bid, txt, trang = (*x, None) if len(x) == 2 else x
        ds.append(Khoi(block_id=bid, tai_lieu=bid.split(":")[0], file="f", van_ban=txt, trang=trang))
    theo: dict[str, list[Khoi]] = {}
    for k in ds:
        theo.setdefault(k.tai_lieu, []).append(k)
    vi_tri = {k.block_id: i for d in theo.values() for i, k in enumerate(d)}
    return GoiDaParse(Path("."), summary or {}, {k.block_id: k for k in ds}, theo, vi_tri, chunks or {})
