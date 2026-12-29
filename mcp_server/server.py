"""MCP server `sidecar-doc`: wrapper mỏng bọc bid_core. Không chứa logic nghiệp vụ.

Chạy: python -m mcp_server.server   (stdio)
Đã có law_* (0.6), msc_* (tra cứu qua trình duyệt, lưu kết quả), hsmt_parse (1.1). Các nhóm khác thêm dần theo plan.
"""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from bid_core import __version__
from bid_core import muasamcong as core_msc
from bid_core.law import tra_cuu

mcp = FastMCP("sidecar-doc")


@mcp.tool()
async def bid_status() -> dict:
    """Trạng thái lõi bid-assistant: phiên bản, thư mục dữ liệu (BID_HOME), law-wiki, công cụ đã có.
    Gọi đầu tiên khi chạy từ plugin: `bid_home_dat = false` nghĩa là dữ liệu đang ghi vào thư mục plugin
    (mất khi cập nhật), phải đặt biến môi trường BID_HOME."""
    import os

    from bid_core.paths import HOME_ENV, bid_home, canh_bao_moi_truong, law_wiki_dir

    canh_bao = canh_bao_moi_truong()
    return {"version": __version__, "bid_home": str(bid_home()), "bid_home_dat": bool(os.environ.get(HOME_ENV)),
            "law_wiki": str(law_wiki_dir()), "canh_bao": canh_bao,
            "tools": [t.name for t in await mcp.list_tools()]}


@mcp.tool()
def law_get_article(van_ban: str, dieu: str, khoan: str | None = None, diem: str | None = None,
                    ngay: str | None = None) -> dict:
    """Nguyên văn Điều/khoản/điểm của Luật Đấu thầu (bản hợp nhất), NĐ 214/2025, NĐ 349/2026, TT 79/2025,
    TT 134/2026 (đọc thẳng law-wiki), NĐ 98/2021 về quản lý thiết bị y tế (bản hợp nhất 2026) và Luật 91/2025
    bảo vệ dữ liệu cá nhân (không RAG), kèm vị trí, trạng thái hiệu lực và nguyên văn phần sửa đổi. van_ban nhận 'NĐ 214/2025',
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
def law_get_mau(mau: str, muc: str, tieu_muc: str | None = None) -> dict:
    """Nguyên văn Mục E-CDNT (Chương I, Chỉ dẫn nhà thầu, không được sửa) của mẫu E-HSMT TT 79/2025.
    mau: '4A' (hàng hóa, một giai đoạn một túi). Ví dụ muc='18', tieu_muc='8' → Mục 18.8."""
    from bid_core.law.mau import get_muc

    return get_muc(mau, muc, tieu_muc)


@mcp.tool()
def msc_luu_tra_cuu(loai: str, ma: str, du_lieu: dict | list, url: str) -> dict:
    """Lưu kết quả vừa đọc trên trang muasamcong (qua trình duyệt người dùng đã đăng nhập) kèm URL + thời điểm.
    loai: tbmt | bien_ban_mo_thau | kqlcnt (ma = IB…), khlcnt (ma = PL…), gia (ma = từ khóa).
    Chỉ ghi đúng những gì đọc được trên trang; ô trống ghi "chưa có". Quy trình: references/tra-cuu-muasamcong.md."""
    return core_msc.msc_luu_tra_cuu(loai, ma, du_lieu, url).to_dict()


@mcp.tool()
def msc_watchlist(action: str = "list", unit_id: str = "", name: str = "") -> dict:
    """Danh sách chủ đầu tư theo dõi: list / add / remove."""
    return core_msc.msc_watchlist(action, unit_id or None, name or None).to_dict()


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
def hsmt_extract_prepare(pkg_dir: str) -> dict:
    """Chia các chunk đã parse của một gói thành lô khối cho bước trích yêu cầu (đọc toàn văn, không RAG).
    Trả danh sách lô (file .md có [block_id]); đọc hướng dẫn references/trich-yeu-cau.md rồi trích từng lô."""
    from bid_core import extract

    return extract.prepare(pkg_dir)


@mcp.tool()
def hsmt_extract_save(pkg_dir: str, lo: str, data: dict) -> dict:
    """Lưu kết quả trích của một lô (JSON theo references/hsmt_extract.schema.json). Kiểm schema (lỗi thì không
    lưu), kiểm từng quote với nguyên văn khối và báo quote không khớp, khối chưa xác nhận đã đọc để sửa ngay."""
    from bid_core import extract

    return extract.save_lo(pkg_dir, lo, data)


@mcp.tool()
def hsmt_extract_check(pkg_dir: str) -> dict:
    """Gộp mọi lô: kiểm quote (khớp mờ >= 0,95, không khớp thì needs_review), kiểm độ phủ tất định, lập cờ bất
    thường kèm căn cứ đã tra law-wiki, xuất TSKT_SO_SANH.xlsx và bảng theo mẫu của HSMT (nếu có)."""
    from bid_core import extract

    return extract.check(pkg_dir)


@mcp.tool()
def hsmt_kiem_chap_nhan(pkg_dir: str, file: str = "") -> dict:
    """Đọc cột "Đánh giá" của TSKT_SO_SANH.xlsx đã điền: đếm "Chấp nhận được" theo (phần, nhóm yêu cầu), so với
    ngưỡng % đọc từ HSMT (thường 30%), báo nhóm vượt ngưỡng và dòng "Chấp nhận được" đặt trên tiêu chí cơ bản. Là cờ
    cho người duyệt, không phải kết luận của tổ chuyên gia."""
    from bid_core.extract.chap_nhan import kiem

    return kiem(pkg_dir, file or None)


@mcp.tool()
def hsmt_sua_doi(pkg_dir: str, pkg_dir_cu: str) -> dict:
    """So HSMT sửa đổi (bản mới, đã parse) với bản cũ: dóng khối theo nội dung từng tài liệu, liệt kê khối đổi/thêm/bớt
    và yêu cầu đã trích chạm vào chúng ("cần xem lại"). Ghi sua_doi.json, sua_doi.md trong _parsed của bản mới."""
    from bid_core.sua_doi import chay

    return chay(pkg_dir, pkg_dir_cu)


@mcp.tool()
def hsmt_duyet_nhap(pkg_dir: str, db: str = "", file: str = "", nguoi: str = "nguoi_duyet") -> dict:
    """Nhập quyết định người duyệt ghi ở cột I sheet Can_xem (Đúng / Sai / "Sửa: ..." / "Hỏi CĐT: ...") vào bảng
    nhat_ky của SQLite (chỉ ghi thêm, bỏ qua dòng đã nhập y hệt) và quyet_dinh.json. Không tự sửa yêu cầu hay cờ.
    `file`: bảng đã điền đặt tên khác; quyết định được chép sang TSKT_SO_SANH.xlsx theo mã dòng."""
    from bid_core.extract.duyet import nhap
    from bid_core.muasamcong import db_mac_dinh

    return nhap(pkg_dir, db or db_mac_dinh(), nguoi, file or None)


@mcp.tool()
def cap_nhap_bang_ke(xlsx: str, db: str = "") -> dict:
    """Nhập bảng kê năng lực (Excel theo mẫu TT 79 Mẫu 4A: sheet 05A, 07, 08) vào kho năng lực SQLite. Không đọc
    sheet nhân sự. Bảng kê là tài liệu tự soạn: kết luận dựa trên nó có bằng chứng "chưa đủ"."""
    from bid_core.db import connect
    from bid_core.muasamcong import db_mac_dinh
    from bid_core.nang_luc import nhap

    conn = connect(db or db_mac_dinh())
    try:
        return nhap(conn, xlsx)
    finally:
        conn.close()


@mcp.tool()
def med_tim_doan(ma_model: str, tu_khoa: str, db: str = "") -> dict:
    """Tìm đoạn nguyên văn trong catalogue/HDSD/giấy tờ pháp lý của một model đã nạp thư viện (`bid doan nap`), kèm
    file, trang, loại nguồn. `ma_model` = mã ở cấu hình chuẩn hãng; đoạn phải có đủ mọi từ khóa (dùng từ của ngôn
    ngữ tài liệu, thường là tiếng Anh). Danh sách rỗng = chưa có bằng chứng, không viết thay. `cach_doc` = doc_anh
    là câu chép từ trang ảnh, cần người xem."""
    from bid_core.db import connect
    from bid_core.doan_catalogue import tim
    from bid_core.muasamcong import db_mac_dinh

    conn = connect(db or db_mac_dinh())
    try:
        return {"doan": tim(conn, ma_model, tu_khoa)}
    finally:
        conn.close()


@mcp.tool()
def med_so_sanh(cap: list[dict]) -> list[dict]:
    """So thông số chào với yêu cầu HSMT bằng code (LLM không tự so số). Mỗi phần tử: {"yc": {tham_so, toan_tu,
    gia_tri, don_vi, dieu_kien_do} như dòng trích, "chao": {gia_tri, don_vi?, dieu_kien_do?} chép nguyên văn từ tài
    liệu của máy}. Trả {ket_qua: dat / khong_dat / can_lam_ro, ly_do, canh_bao?} theo đúng thứ tự;
    có canh_bao thì phải nêu cho người dùng. Không có giá trị trong tài
    liệu thì để gia_tri trống, không điền thay."""
    from bid_core.so_sanh import so_sanh

    return [so_sanh(c["yc"], c["chao"]) for c in cap]


@mcp.tool()
def med_chao_chuan_bi(pkg_dir: str, phan: str, ma_model: str, ra: str = "", db: str = "") -> dict:
    """Lập phiếu việc dựng cấu hình chào: yêu cầu của phần + cấu hình chuẩn hãng của model. Đọc file `phieu` trả về rồi
    điền đề xuất theo skill `tskt-dap-ung`."""
    from bid_core.dap_ung import chuan_bi_goi
    from bid_core.db import connect
    from bid_core.muasamcong import db_mac_dinh

    conn = connect(db or db_mac_dinh())
    try:
        return chuan_bi_goi(conn, pkg_dir, phan, ma_model, ra or None)
    finally:
        conn.close()


@mcp.tool()
def med_chao_dung(pkg_dir: str, de_xuat: str, ra: str = "", db: str = "") -> dict:
    """Đề xuất (đường dẫn file JSON) → cấu hình chào và bảng đáp ứng BẢN NHÁP. Code kiểm câu trích, số, đơn vị rồi mới so
    ngưỡng; có `loi` thì sửa đề xuất và chạy lại. Không khóa cấu hình: người duyệt chốt rồi mới `bid cau-hinh-khoa`."""
    from bid_core.dap_ung import dung_goi
    from bid_core.db import connect
    from bid_core.muasamcong import db_mac_dinh

    conn = connect(db or db_mac_dinh())
    try:
        return dung_goi(conn, pkg_dir, de_xuat, ra or None)
    finally:
        conn.close()


@mcp.tool()
def cap_boc_tach(nguon: list[str], ra: str = "") -> dict:
    """Bóc giấy tờ PDF/PNG/JPG (file hoặc thư mục) thành chữ từng trang vào data/boc-tach. Trang ảnh được kết xuất PNG:
    đọc ảnh trong `can_doc`, chép nguyên văn vào `tr-<N>.md` cùng thư mục, gọi lại để biết còn trang nào. Không trả nội
    dung. Hồ sơ nhân sự là dữ liệu cá nhân: không mở ảnh hay file chữ của chúng khi chưa ẩn danh."""
    from bid_core.boc_tach import boc
    from bid_core.paths import bid_home

    return boc(nguon, ra or bid_home() / "data" / "boc-tach")


@mcp.tool()
def med_luu_hanh_chuan_bi(phieu: str, chao: list[str]) -> dict:
    """Lập phiếu trống kiểm số lưu hành từ các file *-chao-nhap.json. Điền phiếu từ giấy tờ đã bóc tách theo
    references/so-luu-hanh-uu-dai.md rồi gọi med_luu_hanh_kiem. Không ghi đè phiếu đã có."""
    from bid_core.luu_hanh import lap_phieu

    return lap_phieu(chao, phieu)


@mcp.tool()
def med_luu_hanh_kiem(phieu: str, pkg_dir: str = "") -> dict:
    """Kiểm phân loại A/B/C/D, số lưu hành, model, chủ sở hữu, hiệu lực ở ngày đóng thầu theo phiếu đã điền. Kết quả là cờ
    kèm Điều, khoản NĐ 98/2021, không phải kết luận. `pkg_dir`: liệt kê thêm yêu cầu của HSMT về giấy lưu hành."""
    from bid_core.luu_hanh import kiem

    return kiem(phieu, pkg_dir or None)


@mcp.tool()
def rules_uu_dai(phieu: str, pkg_dir: str = "") -> dict:
    """Tính ưu đãi hàng Việt Nam (Điều 5, 6 NĐ 214/2025), ΔG và xếp hạng từ phiếu JSON. Code tính, LLM không tự tính.
    Giá dự thầu là thông tin mật: chỉ dùng số người dùng đưa; không thì để người dùng tự gõ vào sheet Thu_gia."""
    from bid_core.uu_dai import chay

    return chay(phieu, pkg_dir or None)


@mcp.tool()
def msc_hsdt_prepare(pkg_dir: str, ke_hoach: str, ra: str = "", db: str = "") -> dict:
    """Lập E-HSDT BẢN NHÁP từ kế hoạch hồ sơ (đường dẫn JSON, cách viết: skill hsdt-draft): bảng tài liệu cần bổ sung, ma
    trận yêu cầu → bằng chứng, dữ liệu webform, mẫu của HSMT, thuyết minh và thư mục gói nộp đã kiểm kèm sha256.
    KHÔNG upload, KHÔNG ký số, không gọi cổng muasamcong. `chua_duoc_nop` = việc phải xong trước khi người dùng nộp."""
    from bid_core.db import connect
    from bid_core.hsdt import lap
    from bid_core.muasamcong import db_mac_dinh

    conn = connect(db or db_mac_dinh())
    try:
        return lap(pkg_dir, ke_hoach, ra or None, conn)
    finally:
        conn.close()


@mcp.tool()
def msc_hsdt_kiem(goi_nop_dir: str) -> dict:
    """Kiểm lại thư mục goi-nop ngay trước khi người dùng tự nộp: file đổi, mất, thêm lạ, còn là bản nháp, file Word
    còn chỗ trống, dấu nháp, chú thích, sai khổ giấy (`word_can_sua`)."""
    from bid_core.goi_nop import kiem

    return kiem(goi_nop_dir)


@mcp.tool()
def rules_nlkn(pkg_dir: str, phan: list[str] | None = None, ghi: bool = False, ghi_de: str = "", db: str = "") -> dict:
    """Tự kiểm năng lực, kinh nghiệm theo Bảng số 01 Chương III: ngưỡng đọc từ HSMT bằng code (kèm block_id +
    quote), số liệu từ kho năng lực. Kết quả từng tiêu chí: dat / khong_dat / thieu_du_lieu / can_xem. `phan` = mã
    phần dự thầu (gói nhiều phần). `ghi` = ghi vào nhật ký đối chiếu. Không phải kết luận của tổ chuyên gia."""
    from bid_core.db import connect
    from bid_core.muasamcong import db_mac_dinh
    from bid_core.rules_nlkn import chay

    conn = connect(db or db_mac_dinh())
    try:
        return chay(pkg_dir, conn, phan, ghi, ghi_de or None)
    finally:
        conn.close()


@mcp.tool()
def rules_doi_chieu_ghi(ma_tbmt: str, tieu_chi: str, ket_qua: str, bang_chung: list[dict] | None = None,
                        yeu_cau: dict | None = None, can_cu: list | None = None, giai_thich: str = "",
                        nguoi: str = "code", goc: str = ".", db: str = "") -> dict:
    """Ghi thêm một kết luận vào nhật ký đối chiếu (chỉ ghi thêm). `bang_chung` = [{file, loai_nguon:
    phap_ly|hang|ncc_tu_soan, trang?, url?, ngay_tai?}], file tương đối với `goc`; sha256 do code tính.
    `ket_qua` phải do code/rules engine tính, không do LLM tự kết luận."""
    from bid_core.db import connect
    from bid_core.doi_chieu import ghi
    from bid_core.muasamcong import db_mac_dinh

    conn = connect(db or db_mac_dinh())
    try:
        return ghi(conn, ma_tbmt, tieu_chi, ket_qua, bang_chung, yeu_cau=yeu_cau, can_cu=can_cu,
                   giai_thich=giai_thich or None, nguoi=nguoi, goc=goc)
    finally:
        conn.close()


@mcp.tool()
def rules_doi_chieu_kiem(ma_tbmt: str, goc: str = ".", db: str = "") -> dict:
    """Tính lại sha256 file bằng chứng của mọi kết luận hiện hành trong gói; file đổi hoặc mất thì ghi thêm bản
    ghi "can_kiem_lai". Trả danh sách tiêu chí cần kiểm lại và kết luận hiện hành."""
    from bid_core.db import connect
    from bid_core.doi_chieu import hien_hanh, kiem_lai
    from bid_core.muasamcong import db_mac_dinh

    conn = connect(db or db_mac_dinh())
    try:
        return {**kiem_lai(conn, ma_tbmt, goc), "hien_hanh": hien_hanh(conn, ma_tbmt)}
    finally:
        conn.close()


@mcp.tool()
def msc_hsmt_import(code: str, src: str = "", url: str = "", max_age_h: float = 24) -> dict:
    """Nhận E-HSMT (PDF + Excel phạm vi cung cấp) vừa tải trên trình duyệt vào HSMT-HSDT/<IB>/: kiểm PDF đúng
    mã IB, sha256, manifest kèm URL + thời điểm tải. `src` = thư mục tải về (mặc định ~/Downloads).
    Quy trình tải: references/tai-hsmt.md. Không tải hay đăng nhập thay người dùng."""
    from bid_core.hsmt_import import hsmt_import

    return hsmt_import(code, src or None, url, max_age_h).to_dict()


def main() -> None:
    import os

    from bid_core.paths import HOME_ENV, bid_home

    # Đường dẫn tương đối (HSMT-HSDT/<IB>, goc=".", data/...) tính từ thư mục dữ liệu, không từ thư mục plugin.
    if os.environ.get(HOME_ENV) and bid_home().is_dir():
        os.chdir(bid_home())
    mcp.run()


if __name__ == "__main__":
    main()
