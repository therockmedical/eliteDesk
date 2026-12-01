"""MCP server `sidecar-doc`: wrapper mỏng bọc bid_core. Không chứa logic nghiệp vụ.

Chạy: python -m mcp_server.server   (stdio)
Đã có law_* (0.6). Các nhóm msc_*, hsmt_*... thêm dần theo plan (0.3, 1.x).
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from bid_core import __version__
from bid_core.law import tra_cuu

mcp = FastMCP("sidecar-doc")


@mcp.tool()
def bid_status() -> dict:
    """Trạng thái lõi bid-assistant (phiên bản, công cụ đã có)."""
    return {"version": __version__, "tools": ["bid_status", "hsmt_parse", "law_get_article", "law_check_status", "law_verify_quote"]}


@mcp.tool()
def law_get_article(van_ban: str, dieu: str, khoan: str | None = None, diem: str | None = None,
                    ngay: str | None = None) -> dict:
    """Nguyên văn Điều/khoản/điểm của NĐ 214/2025, NĐ 349/2026, TT 79/2025, TT 134/2026 (đọc thẳng law-wiki,
    không RAG), kèm vị trí, trạng thái hiệu lực và nguyên văn phần sửa đổi. van_ban nhận 'NĐ 214/2025',
    '214/2025/NĐ-CP' hoặc 'nd-214-2025'. ngay (YYYY-MM-DD) là mốc gói thầu để cảnh báo chuyển tiếp."""
    return tra_cuu.get_article(van_ban, dieu, khoan, diem, ngay=ngay)


@mcp.tool()
def law_check_status(van_ban: str, dieu: str, khoan: str | None = None, ngay: str | None = None) -> dict:
    """Trạng thái hiệu lực theo Điều/khoản (active | amended | superseded | khong_co) và văn bản sửa đổi."""
    return tra_cuu.check_status(van_ban, dieu, khoan, ngay=ngay)


@mcp.tool()
def law_verify_quote(van_ban: str, dieu: str, quote: str, khoan: str | None = None, diem: str | None = None) -> dict:
    """Kiểm một trích dẫn có đúng nguyên văn Điều/khoản không (khớp mờ >= 0,95, xét cả nội dung sửa đổi)."""
    return tra_cuu.verify_quote(van_ban, dieu, quote, khoan, diem)



@mcp.tool()
def hsmt_parse(pkg_dir: str, lots: list[str] | None = None) -> dict:
    """Đọc một bộ E-HSMT (PDF webform + File_IB*.zip): ghi khối có block_id, 6 chunk, TSKT thô vào
    <pkg_dir>/_parsed và trả tóm tắt (bản đồ trang, phần/lô, tài liệu, cảnh báo, ví dụ "cần OCR")."""
    from pathlib import Path

    from bid_core.parser import parse_package, write_outputs

    out = Path(pkg_dir) / "_parsed"
    pkg = parse_package(Path(pkg_dir), out, lots or [])
    write_outputs(pkg, out)
    return {**pkg.summary(), "thu_muc_ket_qua": str(out)}


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
