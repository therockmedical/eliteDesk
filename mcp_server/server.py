"""MCP server `sidecar-doc`: wrapper mỏng bọc bid_core. Không chứa logic nghiệp vụ.

Chạy: python -m mcp_server.server   (stdio)
Đã có law_* (0.6), msc_* (0.3), hsmt_parse (1.1). Các nhóm khác thêm dần theo plan.
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from bid_core import __version__
from bid_core import msc as core_msc
from bid_core.law import tra_cuu

mcp = FastMCP("sidecar-doc")


@mcp.tool()
def bid_status() -> dict:
    """Trạng thái lõi bid-assistant (phiên bản, công cụ đã có)."""
    return {"version": __version__, "tools": [
        "bid_status", "hsmt_parse", "law_get_article", "law_check_status", "law_verify_quote", *core_msc.TOOLS, "msc_hsmt_import",
    ]}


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
def msc_status() -> dict:
    """Kiểm phiên muasamcong (token/cookie, thăm dò API). Gọi trước mỗi lượt tra cứu msc_*."""
    return core_msc.msc_status().to_dict()


@mcp.tool()
def msc_tbmt(code: str = "", unit: str = "", n: int = 5, detail: bool = False) -> dict:
    """TBMT trên muasamcong. `code` = mã IB… (detail=True lấy thêm chi tiết, biên bản mở thầu, kết quả LCNT);
    hoặc `unit` = tên chủ đầu tư để lấy n TBMT mới nhất."""
    return core_msc.msc_tbmt(code or None, unit or None, n, detail).to_dict()


@mcp.tool()
def msc_khlcnt(
    code: str = "", unit: str = "", n: int = 5, date_from: str = "", date_to: str = "", detail: bool = False
) -> dict:
    """KHLCNT trên muasamcong. `code` = mã PL…; hoặc `unit` + n (lọc ngày YYYY-MM-DD tùy chọn)."""
    return core_msc.msc_khlcnt(
        code or None, unit or None, n, date_from or None, date_to or None, detail
    ).to_dict()


@mcp.tool()
def msc_price(
    keyword: str, tab: str = "thiet_bi_vat_tu_y_te", keyword_not: str = "", page_size: int = 20, page: int = 0
) -> dict:
    """Tra giá trúng thầu theo từ khóa (ky_ma_hieu, hãng, xuất xứ, đơn giá, chủ đầu tư)."""
    return core_msc.msc_price(keyword, tab, keyword_not or None, page_size, page).to_dict()


@mcp.tool()
def msc_watchlist(action: str = "list", unit_id: str = "", name: str = "") -> dict:
    """Danh sách đơn vị theo dõi: list / add / remove."""
    return core_msc.msc_watchlist(action, unit_id or None, name or None).to_dict()


@mcp.tool()
def msc_export(code: str) -> dict:
    """Xuất báo cáo một mã IB/PL ra file trong data/msc/exports (không commit)."""
    return core_msc.msc_export(code).to_dict()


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


@mcp.tool()
def msc_hsmt_import(code: str, src: str = "", url: str = "", max_age_h: float = 24) -> dict:
    """Nhận E-HSMT (PDF + Excel phạm vi cung cấp) vừa tải trên trình duyệt vào HSMT/<IB>/: kiểm PDF đúng
    mã IB, sha256, manifest kèm URL + thời điểm tải. `src` = thư mục tải về (mặc định ~/Downloads).
    Quy trình tải: references/tai-hsmt.md. Không tải hay đăng nhập thay người dùng."""
    from bid_core.hsmt_import import hsmt_import

    return hsmt_import(code, src or None, url, max_age_h).to_dict()


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
