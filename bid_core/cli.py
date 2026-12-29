"""CLI: `bid init-db`, `bid parse`, `bid parse-file`, `bid extract-*`, `bid msc-watchlist`, `bid hsmt-import`, `bid duyet-nhap`, `bid doi-chieu`, `bid nang-luc-nhap`, `bid nlkn`, `bid cau-hinh-khoa`, `bid doan`, `bid phu-thuoc`, `bid chao`, `bid boc-tach`, `bid luu-hanh`, `bid uu-dai`, `bid hsdt`, `bid sua-doi`, `bid status`,
`bid law`, `bid law-index`."""

from __future__ import annotations

import argparse
import json
import sys
from contextlib import closing
from pathlib import Path

from bid_core import __version__
from bid_core import muasamcong as core_msc
from bid_core.db import connect


def _add_msc(sub) -> None:
    w = sub.add_parser("msc-watchlist", help="Danh sách chủ đầu tư theo dõi (SQLite bid_core)")
    w.add_argument("action", choices=core_msc.WATCHLIST_ACTIONS, nargs="?", default="list")
    w.add_argument("--id", dest="unit_id")
    w.add_argument("--name")


def _cmd_parse(args) -> int:
    from bid_core.parser import format_report, parse_package, write_outputs
    from bid_core.parser.egp import detect_sections, extract_lots, parse_cover_metadata
    from bid_core.parser.package import find_webform_pdf
    from bid_core.parser.pdf_reader import read_pdf_pages

    targets = [Path(args.target)]
    if args.all:
        targets = [d for d in sorted(Path(args.target).iterdir()) if d.is_dir() and list(d.glob("*.pdf"))]
    lots = [x.strip() for x in args.lots.split(",") if x.strip()] if args.lots else []
    rc = 0
    for t in targets:
        if not t.is_dir():
            print(f"Không thấy thư mục: {t}", file=sys.stderr)
            rc = 1
            continue
        if args.list_lots:
            pdf = find_webform_pdf(t)
            if not pdf:
                print(f"{t.name}: không có PDF")
                continue
            pages = read_pdf_pages(pdf)
            meta = parse_cover_metadata(pages[0] if pages else "")
            secs = detect_sections(pages)
            found = extract_lots(pages, secs["chuong_2_ebdl"]) if "chuong_2_ebdl" in secs else []
            print(f"{t.name} | {meta.get('etbmt')} | {len(pages)} trang | {len(found)} phần/lô")
            for i, lt in enumerate(found, 1):
                print(f"  {i:3d}. {lt['code']} | BĐDT {lt['bid_security_vnd']:>12s} | {lt['name'][:85]}")
            continue
        out = Path(args.out) if args.out and not args.all else t / "_parsed"
        pkg = parse_package(t, out, lots)
        write_outputs(pkg, out)
        print(format_report(pkg))
        print(f"Đã ghi kết quả vào {out}")
    return rc


def _cmd_parse_file(args) -> int:
    from bid_core.parser import OK, parse_document

    d = parse_document(Path(args.file), args.ma)
    if args.json:
        for b in d.blocks:
            print(json.dumps(b.to_dict(), ensure_ascii=False))
    else:
        print(json.dumps(d.summary(), ensure_ascii=False, indent=2))
    return 0 if d.trang_thai == OK else 2


def _cmd_extract(args) -> int:
    from bid_core import extract

    if args.cmd == "extract-prepare":
        r = extract.prepare(args.target)
    elif args.cmd == "extract-save":
        r = extract.save_lo(args.target, args.lo, Path(args.json_file).read_text(encoding="utf-8"))
    else:
        r = extract.check(args.target)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r.get("ok", True) else 1


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows console mặc định cp1252
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(prog="bid", description="bid-assistant CLI")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)
    init = sub.add_parser("init-db", help="Tạo CSDL SQLite theo schema")
    init.add_argument("path", help="Ví dụ data/bid.sqlite3")
    law = sub.add_parser("law", help="Tra luật: nguyên văn Điều/khoản + trạng thái hiệu lực")
    law.add_argument("van_ban", help="Ví dụ 'NĐ 214/2025' hoặc nd-214-2025")
    law.add_argument("dieu")
    law.add_argument("khoan", nargs="?")
    law.add_argument("--diem")
    law.add_argument("--ngay", help="Mốc gói thầu YYYY-MM-DD (cảnh báo chuyển tiếp)")
    idx = sub.add_parser("law-index", help="Xuất chỉ mục {văn bản, Điều, khoản, điểm} -> vị trí (JSON)")
    idx.add_argument("--out", help="File JSON; bỏ trống thì in ra màn hình")
    _add_msc(sub)
    hi = sub.add_parser("hsmt-import", help="Nhận E-HSMT vừa tải vào HSMT-HSDT/<IB>/ (kiểm mã IB, sha256, manifest)")
    hi.add_argument("code", help="Mã IB")
    hi.add_argument("--src", help="Thư mục tải về hoặc file PDF (mặc định ~/Downloads)")
    hi.add_argument("--url", default="", help="URL trang chi tiết TBMT")
    hi.add_argument("--max-age-h", type=float, default=24)

    ps = sub.add_parser("parse", help="Đọc một bộ E-HSMT (PDF webform + File_IB*.zip)")
    ps.add_argument("target", help="Thư mục gói, ví dụ HSMT-HSDT/IB2600622367 (hoặc thư mục cha khi dùng --all)")
    ps.add_argument("--out", help="Thư mục kết quả (mặc định <gói>/_parsed)")
    ps.add_argument("--lots", default="", help="Lọc mã phần/lô, phân cách bằng dấu phẩy")
    ps.add_argument("--list-lots", action="store_true", help="Chỉ liệt kê phần/lô")
    ps.add_argument("--all", action="store_true", help="Chạy mọi thư mục con có PDF")

    pf = sub.add_parser("parse-file", help="Đọc một file DOCX/PDF/XLSX thành khối")
    pf.add_argument("file")
    pf.add_argument("--ma", default="F1", help="Tiền tố block_id (mặc định F1)")
    pf.add_argument("--json", action="store_true", help="In từng khối dạng JSON lines")

    ep = sub.add_parser("extract-prepare", help="Chia chunk đã parse thành lô cho LLM đọc (trích yêu cầu)")
    ep.add_argument("target", help="Thư mục gói (có _parsed/)")
    es = sub.add_parser("extract-save", help="Kiểm schema + quote và lưu kết quả LLM của một lô")
    es.add_argument("target")
    es.add_argument("lo", help="Mã lô, ví dụ 05_chuong_v_tskt__1")
    es.add_argument("json_file", help="File JSON theo references/hsmt_extract.schema.json")
    ec = sub.add_parser("extract-check", help="Gộp các lô, kiểm quote, độ phủ, cờ + căn cứ, xuất bảng đáp ứng")
    ec.add_argument("target")
    kc = sub.add_parser("kiem-chap-nhan", help="Đếm 'Chấp nhận được' trên TSKT_SO_SANH.xlsx đã điền, so ngưỡng %% của HSMT")
    kc.add_argument("target", help="Thư mục gói (có _parsed/extract/ket_qua.json)")
    kc.add_argument("--file", help="Bảng đã điền (mặc định _parsed/extract/TSKT_SO_SANH.xlsx)")
    sub.add_parser("status", help="Kiểm môi trường: BID_HOME, law-wiki (như MCP bid_status)")
    sd = sub.add_parser("sua-doi", help="So HSMT sửa đổi với bản cũ (theo nội dung khối), đánh dấu yêu cầu bị ảnh hưởng")
    sd.add_argument("target", help="Thư mục gói bản mới (đã bid parse)")
    sd.add_argument("--cu", required=True, help="Thư mục gói bản cũ (đã bid parse)")
    dn = sub.add_parser("duyet-nhap", help="Nhập quyết định ở cột I sheet Can_xem vào nhật ký SQLite")
    dn.add_argument("target", help="Thư mục gói (có _parsed/extract/TSKT_SO_SANH.xlsx)")
    dn.add_argument("--file", help="Bảng đã điền đặt tên khác (đọc từ đó, chép quyết định sang TSKT_SO_SANH.xlsx)")
    dn.add_argument("--nguoi", default="nguoi_duyet", help="Người duyệt")
    dn.add_argument("--db", help="CSDL SQLite (mặc định $BID_DB hoặc data/bid.sqlite3)")
    nn = sub.add_parser("nang-luc-nhap", help="Nhập bảng kê năng lực (mẫu TT 79 Mẫu 4A, Excel) vào kho SQLite")
    nn.add_argument("xlsx")
    nn.add_argument("--db", help="CSDL SQLite (mặc định $BID_DB hoặc data/bid.sqlite3)")
    nl = sub.add_parser("nlkn", help="Tự kiểm năng lực, kinh nghiệm (Bảng số 01) của gói với kho năng lực")
    nl.add_argument("target", help="Thư mục gói đã parse")
    nl.add_argument("--phan", default="", help="Mã phần dự thầu, cách nhau dấu phẩy (gói nhiều phần)")
    nl.add_argument("--ghi-de", help="File JSON ghi đè ngưỡng khi code không đọc được")
    nl.add_argument("--ghi", action="store_true", help="Ghi kết quả vào nhật ký đối chiếu")
    nl.add_argument("--db", help="CSDL SQLite (mặc định $BID_DB hoặc data/bid.sqlite3)")
    ck = sub.add_parser("cau-hinh-khoa", help="Khóa cấu hình đã duyệt bằng mã băm: cấu hình chào (1.18) hoặc chuẩn hãng (1.19)")
    ck.add_argument("ma_tbmt", help="Mã IB (với --chuan-hang ghi '-')")
    ck.add_argument("xlsx", help="Bảng cấu hình chào đã duyệt (có sheet CauHinh_Chao)")
    ck.add_argument("--nguoi", required=True, help="Người duyệt")
    ck.add_argument("--chuan-hang", action="store_true", help="Sheet CauHinh_ChuanHang, cột đầu là mã model (1.19)")
    ck.add_argument("--db", help="CSDL SQLite (mặc định $BID_DB hoặc data/bid.sqlite3)")
    dt = sub.add_parser("doan", help="Thư viện đoạn catalogue (2.2): nạp, gắn câu nguyên văn, tìm, xuất bảng")
    dt.add_argument("viec", choices=("nap", "gan", "doi-chieu", "tim", "bang"))
    dt.add_argument("tham_so", nargs="+",
                     help="nap <thư mục kho catalogue> | gan <file.json> | doi-chieu <thư mục bản đọc lại trang ảnh> | tim <mã model> <từ khóa> | bang <file.xlsx>")
    dt.add_argument("--db", help="CSDL SQLite (mặc định $BID_DB hoặc data/bid.sqlite3)")
    pt = sub.add_parser("phu-thuoc", help="Kiểm cấu hình đã khóa theo luật phụ thuộc thành phần (2.3)")
    pt.add_argument("code", help="mã TBMT, hoặc '-' cho cấu hình chuẩn hãng")
    pt.add_argument("phan", help="mã phần, hoặc mã model với '-'")
    pt.add_argument("--db", help="CSDL SQLite (mặc định $BID_DB hoặc data/bid.sqlite3)")
    ch = sub.add_parser("chao", help="Dựng cấu hình chào (2.5) và bảng đáp ứng (2.6) bản nháp cho một phần")
    ch.add_argument("viec", choices=("chuan-bi", "dung"))
    ch.add_argument("target", help="Thư mục gói (có _parsed/extract/ket_qua.json)")
    ch.add_argument("tham_so", nargs="+", help="chuan-bi: <mã phần> <mã model> | dung: <đề xuất.json>")
    ch.add_argument("--ra", help="Thư mục ghi (mặc định data/cau-hinh/<IB>)")
    ch.add_argument("--db", help="CSDL SQLite (mặc định $BID_DB hoặc data/bid.sqlite3)")
    bt = sub.add_parser("boc-tach", help="Bóc giấy tờ PDF, ảnh scan thành chữ từng trang; trang ảnh kết xuất PNG để đọc")
    bt.add_argument("nguon", nargs="+", help="File PDF/PNG/JPG hoặc thư mục")
    bt.add_argument("--ra", help="Thư mục ghi (mặc định data/boc-tach)")
    lh = sub.add_parser("luu-hanh", help="Kiểm phân loại, số lưu hành của hàng chào (2.7); cách điền: references/so-luu-hanh-uu-dai.md")
    lh.add_argument("viec", choices=("chuan-bi", "kiem"))
    lh.add_argument("file", nargs="+", help="chuan-bi: <phiếu ghi ra.json> <chao-nhap.json>... | kiem: <phiếu.json>")
    lh.add_argument("--chuan-hang", action="store_true", help="chuan-bi: lấy cấu hình chuẩn hãng trong CSDL")
    lh.add_argument("--goi", help="kiem: thư mục gói, để liệt kê yêu cầu của HSMT về giấy lưu hành")
    lh.add_argument("--db", help="CSDL SQLite (mặc định $BID_DB hoặc data/bid.sqlite3)")
    ud = sub.add_parser("uu-dai", help="Tính ưu đãi hàng Việt Nam, ΔG, xếp hạng (2.8); cách điền: references/so-luu-hanh-uu-dai.md")
    ud.add_argument("viec", choices=("tinh", "bang-gia"))
    ud.add_argument("file", help="tinh: <phiếu.json> | bang-gia: <file.xlsx> trống để tự gõ giá trong Excel")
    ud.add_argument("--goi", help="tinh: thư mục gói, để đối chiếu phương pháp, mức ưu đãi và ΔG với HSMT")
    hs = sub.add_parser("hsdt", help="Lập E-HSDT bản nháp và gói nộp (giai đoạn 3); không upload, không ký")
    hs.add_argument("viec", choices=("lap", "kiem"))
    hs.add_argument("target", help="lap: thư mục gói (có _parsed/extract/ket_qua.json) | kiem: thư mục goi-nop")
    hs.add_argument("ke_hoach", nargs="?", help="lap: file kế hoạch hồ sơ JSON (cách viết: skills/hsdt-draft)")
    hs.add_argument("--ra", help="Thư mục ghi (mặc định: thư mục chứa file kế hoạch)")
    hs.add_argument("--db", help="CSDL SQLite (mặc định $BID_DB hoặc data/bid.sqlite3)")
    dc = sub.add_parser("doi-chieu", help="Kiểm lại nhật ký đối chiếu: bằng chứng đổi/mất thì kết luận cần kiểm lại")
    dc.add_argument("ma_tbmt", help="Mã IB")
    dc.add_argument("--goc", default=".", help="Thư mục gốc của đường dẫn file bằng chứng (mặc định thư mục hiện tại)")
    dc.add_argument("--db", help="CSDL SQLite (mặc định $BID_DB hoặc data/bid.sqlite3)")

    args = p.parse_args(argv)
    if args.cmd.startswith("extract-"):
        return _cmd_extract(args)
    if args.cmd == "kiem-chap-nhan":
        from bid_core.extract.chap_nhan import kiem

        r = kiem(args.target, args.file)
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 1 if r["can_xem"] else 0
    if args.cmd == "status":
        import os

        from bid_core.paths import HOME_ENV, bid_home, canh_bao_moi_truong, law_wiki_dir

        cb = canh_bao_moi_truong()
        print(json.dumps({"version": __version__, "bid_home": str(bid_home()),
                          "bid_home_dat": bool(os.environ.get(HOME_ENV)), "law_wiki": str(law_wiki_dir()),
                          "canh_bao": cb}, ensure_ascii=False, indent=1))
        return 1 if cb else 0
    if args.cmd == "sua-doi":
        from bid_core.sua_doi import chay

        print(json.dumps(chay(args.target, args.cu), ensure_ascii=False, indent=1))
        return 0
    if args.cmd == "duyet-nhap":
        from bid_core.extract.duyet import nhap
        from bid_core.muasamcong import db_mac_dinh

        r = nhap(args.target, args.db or db_mac_dinh(), args.nguoi, args.file)
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 1 if "loi" in r else 0
    if args.cmd in ("nang-luc-nhap", "nlkn"):
        from bid_core.muasamcong import db_mac_dinh

        with closing(connect(args.db or db_mac_dinh())) as conn:
            if args.cmd == "nang-luc-nhap":
                from bid_core.nang_luc import nhap as nhap_nl

                r = nhap_nl(conn, args.xlsx)
            else:
                from bid_core.rules_nlkn import chay

                r = chay(args.target, conn, [x.strip() for x in args.phan.split(",") if x.strip()], args.ghi,
                         args.ghi_de)
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 1 if "loi" in r else 0
    if args.cmd == "cau-hinh-khoa":
        from bid_core.cau_hinh import khoa
        from bid_core.muasamcong import db_mac_dinh

        with closing(connect(args.db or db_mac_dinh())) as conn:
            r = khoa(conn, args.ma_tbmt, args.xlsx, args.nguoi, "chuan_hang" if args.chuan_hang else "chao")
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 1 if "loi" in r else 0
    if args.cmd == "doan":
        from bid_core import doan_catalogue as dcat
        from bid_core.muasamcong import db_mac_dinh

        if (args.viec == "tim") != (len(args.tham_so) > 1):
            p.error("doan tim cần <mã model> <từ khóa>; nap, gan, doi-chieu, bang cần đúng một tham số")
        with closing(connect(args.db or db_mac_dinh())) as conn:
            if args.viec == "nap":
                r = dcat.nap(conn, args.tham_so[0])
            elif args.viec == "gan":
                with open(args.tham_so[0], encoding="utf-8") as f:
                    r = dcat.gan(conn, json.load(f))
            elif args.viec == "doi-chieu":
                r = dcat.doi_chieu_anh(conn, args.tham_so[0])
            elif args.viec == "tim":
                r = {"doan": dcat.tim(conn, args.tham_so[0], " ".join(args.tham_so[1:]))}
            else:
                r = dcat.xuat(conn, args.tham_so[0])
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 1 if r.get("loi") else 0
    if args.cmd == "phu-thuoc":
        from bid_core import phu_thuoc
        from bid_core.muasamcong import db_mac_dinh

        with closing(connect(args.db or db_mac_dinh())) as conn:
            dong = phu_thuoc.cau_hinh(conn, None if args.code == "-" else args.code, args.phan)
        if not dong:
            p.error(f"không có cấu hình đã khóa cho {args.code} {args.phan}")
        print(json.dumps(phu_thuoc.kiem(dong, phu_thuoc.doc_luat()), ensure_ascii=False, indent=1))
        return 0
    if args.cmd == "chao":
        from bid_core import dap_ung
        from bid_core.muasamcong import db_mac_dinh

        if len(args.tham_so) != (2 if args.viec == "chuan-bi" else 1):
            p.error("chao chuan-bi cần <mã phần> <mã model>; chao dung cần <đề xuất.json>")
        ham = dap_ung.chuan_bi_goi if args.viec == "chuan-bi" else dap_ung.dung_goi
        with closing(connect(args.db or db_mac_dinh())) as conn:
            r = ham(conn, args.target, *args.tham_so, ra=args.ra)
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 1 if r["loi"] else 0
    if args.cmd == "boc-tach":
        from bid_core.boc_tach import boc
        from bid_core.paths import bid_home

        r = boc(args.nguon, args.ra or bid_home() / "data" / "boc-tach")
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 1 if r["loi"] else 0
    if args.cmd == "luu-hanh":
        from bid_core import luu_hanh
        from bid_core.muasamcong import db_mac_dinh

        if args.viec == "kiem":
            r = luu_hanh.kiem(args.file[0], args.goi)
        elif args.chuan_hang:
            with closing(connect(args.db or db_mac_dinh())) as conn:
                r = luu_hanh.lap_phieu(args.file[1:], args.file[0], conn)
        else:
            r = luu_hanh.lap_phieu(args.file[1:], args.file[0])
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 1 if r["loi"] else 0
    if args.cmd == "uu-dai":
        from bid_core import uu_dai

        r = uu_dai.chay(args.file, args.goi) if args.viec == "tinh" else {"loi": [], "file": uu_dai.mau_thu_gia(args.file)}
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 1 if r["loi"] else 0
    if args.cmd == "hsdt":
        from bid_core import goi_nop, hsdt
        from bid_core.muasamcong import db_mac_dinh

        if args.viec == "kiem":
            r = goi_nop.kiem(args.target)
            print(json.dumps(r, ensure_ascii=False, indent=1))
            return 1 if r["mat"] or r["file_la"] or r["doi"] or r["ban_nhap"] or r["word_can_sua"] else 0
        if not args.ke_hoach:
            p.error("hsdt lap cần <thư mục gói> <kế hoạch.json>")
        with closing(connect(args.db or db_mac_dinh())) as conn:
            r = hsdt.lap(args.target, args.ke_hoach, args.ra, conn)
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 1 if r["loi"] else 0
    if args.cmd == "doi-chieu":
        from bid_core.doi_chieu import hien_hanh, kiem_lai
        from bid_core.muasamcong import db_mac_dinh

        with closing(connect(args.db or db_mac_dinh())) as conn:
            r = kiem_lai(conn, args.ma_tbmt, args.goc)
            r["so_tieu_chi"] = len(hien_hanh(conn, args.ma_tbmt))
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 1 if r["can_kiem_lai_moi"] or r["dang_cho_kiem_lai"] else 0
    if args.cmd == "law":
        from bid_core.law.tra_cuu import get_article

        print(json.dumps(get_article(args.van_ban, args.dieu, args.khoan, args.diem, ngay=args.ngay),
                         ensure_ascii=False, indent=1))
    elif args.cmd == "law-index":
        from bid_core.law.corpus import build_index

        out = json.dumps(build_index(), ensure_ascii=False, indent=0)
        if args.out:
            with open(args.out, "w", encoding="utf-8") as f:
                f.write(out)
            print(f"Đã ghi {args.out}")
        else:
            print(out)
    if args.cmd == "init-db":
        connect(args.path).close()
        print(f"Đã tạo {args.path}")
        return 0
    if args.cmd == "parse":
        return _cmd_parse(args)
    if args.cmd == "parse-file":
        return _cmd_parse_file(args)
    if args.cmd == "hsmt-import":
        from bid_core.hsmt_import import hsmt_import

        r = hsmt_import(args.code, args.src, args.url, args.max_age_h)
        print(json.dumps(r.to_dict(), ensure_ascii=False, indent=2))
        return 0 if r.ok else 1
    if args.cmd == "msc-watchlist":
        r = core_msc.msc_watchlist(args.action, args.unit_id, args.name)
        print(json.dumps(r.to_dict(), ensure_ascii=False, indent=2))
        return 0 if r.ok else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
