import json
import unicodedata

import pytest

from bid_core.parser import CAN_OCR, KHONG_HO_TRO, OK, classify_line, parse_document, parse_operator_and_value
from bid_core.parser.attachments import classify_attachment
from bid_core.parser.egp import detect_sections, extract_lots, parse_cover_metadata
from bid_core.parser.package import parse_package, write_outputs
from bid_core.parser.pdf_reader import segment_page
from bid_core.parser.tskt import extract_spec_rows
from tests.hsmt_fixtures import has_unicode_font, make_chuong_v_docx, make_scan_pdf, make_text_pdf, make_zip

# ---------------------------------------------------------------- DOCX


@pytest.fixture
def cv(tmp_path):
    return parse_document(make_chuong_v_docx(tmp_path / "Chương V DA4.docx"), "CV", "chuong_5")


def test_docx_block_id_thu_tu_doan_khong_rong(cv):
    assert cv.trang_thai == OK
    ids = [b.block_id for b in cv.blocks]
    assert ids == [f"CV:{i}" for i in range(1, len(ids) + 1)]
    assert cv.blocks[0].van_ban == "CHƯƠNG V. YÊU CẦU VỀ KỸ THUẬT"
    assert cv.blocks[0].loai == "tieu_de"
    # đoạn rỗng không được đếm; đoạn NFD được chuẩn hóa NFC
    assert cv.blocks[2].van_ban == "Yêu cầu về xuất xứ hàng hóa"
    assert unicodedata.is_normalized("NFC", cv.blocks[2].van_ban)


def test_docx_o_bang_co_toa_do_va_o_gop_chi_dem_mot_lan(cv):
    merged = [b for b in cv.blocks if b.van_ban == "Phần 1: Máy X-quang di động"]
    assert len(merged) == 1
    assert (merged[0].bang, merged[0].hang, merged[0].cot) == (1, 2, 1)
    b = next(b for b in cv.blocks if b.van_ban.startswith("- Nguồn sáng"))
    assert (b.bang, b.hang, b.cot, b.loai) == (1, 7, 2, "o_bang")
    assert cv.blocks[3].hang_tieu_de and cv.blocks[3].hang == 1


def test_block_id_on_dinh_giua_hai_lan_doc(tmp_path):
    p = make_chuong_v_docx(tmp_path / "cv.docx")
    a = parse_document(p, "CV")
    b = parse_document(p, "CV")
    assert [(x.block_id, x.van_ban) for x in a.blocks] == [(x.block_id, x.van_ban) for x in b.blocks]
    assert a.sha256 == b.sha256


def test_offset_khop_van_ban(cv):
    text = cv.text
    for b in cv.blocks:
        assert text[b.bat_dau:b.ket_thuc] == b.van_ban


# ---------------------------------------------------------------- TSKT: sửa lỗi tiêu đề thành thông số


def test_tskt_khong_nhan_tieu_de_thanh_thong_so(cv):
    rows = extract_spec_rows(cv)
    raw = [r.nguyen_van for r in rows]
    for heading in (
        "STT", "Nội dung yêu cầu kỹ thuật", "Phần 1: Máy X-quang di động", "YÊU CẦU CHUNG", "YÊU CẦU KỸ THUẬT",
        "Bộ chuẩn trực:", "- Bảng điều khiển:", "- Điều kiện môi trường:", "2.3 Tấm nhận ảnh 14x17", "YÊU CẦU KHÁC",
    ):
        assert heading not in raw, heading
    # bảng mẫu 21C (biểu mẫu của nhà thầu) không phải bảng thông số
    assert "≥ 5 kW" not in raw
    assert "Thiết bị X Quang di động: kỹ thuật số" in raw  # "tên: giá trị" ngắn vẫn là thông số
    assert len(rows) == 12


def test_tskt_gan_nhom_bo_phan_va_phan(cv):
    rows = {r.nguyen_van: r for r in extract_spec_rows(cv, lots=[{"code": "PP2600507468", "name": "X", "bid_security_vnd": ""}])}
    r = rows["- Nguồn sáng: Halogen hoặc LED"]
    assert (r.lot_code, r.nhom_yc, r.bo_phan) == ("PP2600507468", "ky_thuat", "Bộ chuẩn trực")
    assert rows["+ Hiển thị: LED hoặc LCD"].bo_phan == "Bảng điều khiển"
    assert rows["+ Nhiệt độ tối đa: ≥ 30 độ C"].bo_phan == "Điều kiện môi trường"
    assert rows["+ Nhiệt độ tối đa: ≥ 30 độ C"].nhom_yc == "yeu_cau_chung"
    assert rows["+ Kích thước điểm ảnh: ≤ 140µm"].bo_phan == "Tấm nhận ảnh 14x17"
    assert rows["- Dải đo: 0-100%"].nhom_yc == "dich_vu_bao_hanh"
    assert rows["- Nguồn sáng: Halogen hoặc LED"].block_id.startswith("CV:")


@pytest.mark.parametrize(
    "text,op,unit",
    [
        ("- Công suất máy phát tia tối đa: ≥ 5 kW", ">=", "kW"),
        ("- Dải điện áp: ≤ 40 đến ≥110 kV", "bao_phu", "kV"),
        ("- Dải mAs: Từ ≤ 1mAs đến ≥ 100 mAs", "bao_phu", "mAs"),
        ("+ Kích thước điểm ảnh: ≤ 140µm", "<=", "µm"),
        ("-  Ổ cứng: ≥ 1TB", ">=", "TB"),
        ("- Bảo hành tối thiểu: 12 tháng kể từ ngày nghiệm thu", ">=", "tháng"),
        ("- Dải đo: 0-100%", "bao_phu", "%"),
        ("- Nguồn điện: 220V, 50/60Hz", "=", "V"),
        ("+ Nhiệt độ tối đa: ≥ 30 độ C", ">=", "°C"),
        ("- Kích thước trường chiếu tối đa ≥ 35 x 35 cm", ">=", "cm"),
        ("- Loại bóng: anode cố định hoặc xoay", "co", ""),
        ("- Thời gian giao hàng: ≤ 150 ngày kể từ ngày hợp đồng có hiệu lực", "<=", "ngày"),
        ("- Màn hình: ≥ 14 inchs", ">=", "inch"),
    ],
)
def test_toan_tu_va_don_vi(text, op, unit):
    _, got_op, _, got_unit = parse_operator_and_value(text)
    assert (got_op, got_unit) == (op, unit)


@pytest.mark.parametrize(
    "text,kind",
    [
        ("- Bộ chuẩn trực:", "bo_phan"),
        ("Bộ chuẩn trực", "bo_phan"),
        ("2.3 Tấm nhận ảnh 14x17", "bo_phan"),
        ("YÊU CẦU CẤU HÌNH", "nhom"),
        ("II. YÊU CẦU KỸ THUẬT", "nhom"),
        ("Yêu cầu cấu hình cung cấp", "nhom"),
        ("Phần 2: Monitor theo dõi bệnh nhân 5 thông số", "lo"),
        ("PP2600507468 - Máy X-quang", "lo"),
        ("Thiết bị X Quang di động: kỹ thuật số", "thong_so"),
        ("- Cảnh báo ngưng thở", "thong_so"),
        ("- Có cam kết cung cấp dịch vụ kỹ thuật sau bán hàng.", "thong_so"),
        ("+ Bóng X-quang: 01 Cái", "thong_so"),
    ],
)
def test_classify_line(text, kind):
    assert classify_line(text)[0] == kind


# ---------------------------------------------------------------- PDF


def test_pdf_scan_bao_can_ocr(tmp_path):
    d = parse_document(make_scan_pdf(tmp_path / "scan.pdf"), "F1")
    assert d.trang_thai == CAN_OCR
    assert "cần OCR" in d.ghi_chu
    assert d.blocks == [] and d.trang_khong_chu == [1, 2, 3]


def test_pdf_co_lop_chu_block_id_theo_trang(tmp_path):
    p = make_text_pdf(
        tmp_path / "a.pdf",
        [
            ["Chapter one heading text here", "1. First numbered paragraph that wraps", "onto a second line.",
             "- bullet item: value 5 kW"],
            ["Second page paragraph with enough characters"],
        ],
    )
    d = parse_document(p, "F1")
    assert d.trang_thai == OK and d.so_trang == 2
    ids = [b.block_id for b in d.blocks]
    assert ids[0] == "F1:1.1" and ids[-1] == "F1:2.1"
    assert any(b.van_ban == "1. First numbered paragraph that wraps onto a second line." for b in d.blocks)
    assert d.text[d.blocks[1].bat_dau:d.blocks[1].ket_thuc] == d.blocks[1].van_ban


@pytest.mark.skipif(not has_unicode_font(), reason="cần font Unicode để tạo PDF tiếng Việt")
def test_pdf_tieng_viet_nfc_va_bo_chan_trang(tmp_path):
    p = make_text_pdf(
        tmp_path / "vn.pdf",
        [["Chương V. YÊU CẦU VỀ KỸ THUẬT", "- Công suất máy phát tia tối đa: ≥ 5 kW",
          "Tài liệu được in từ Hệ thống e-GP tại địa chỉ https://muasamcong.mof.gov.vn", "12"]],
    )
    d = parse_document(p, "F1")
    texts = [b.van_ban for b in d.blocks]
    assert "- Công suất máy phát tia tối đa: ≥ 5 kW" in texts
    assert not any("e-GP" in t for t in texts) and "12" not in texts
    assert all(unicodedata.is_normalized("NFC", t) for t in texts)


def test_segment_page():
    text = "MỤC 1. TIÊU ĐỀ\nđoạn một dòng đầu\ntiếp dòng hai.\n- gạch đầu dòng\na) điểm a\nE-CDNT 18.2\n\nđoạn sau dòng trống"
    assert segment_page(text) == [
        "MỤC 1. TIÊU ĐỀ", "đoạn một dòng đầu tiếp dòng hai.", "- gạch đầu dòng", "a) điểm a", "E-CDNT 18.2",
        "đoạn sau dòng trống",
    ]


def test_dinh_dang_chua_ho_tro(tmp_path):
    p = tmp_path / "cu.doc"
    p.write_bytes(b"\xd0\xcf\x11\xe0 not really")
    d = parse_document(p, "F1")
    assert d.trang_thai == KHONG_HO_TRO and ".docx" in d.ghi_chu


# ---------------------------------------------------------------- webform e-GP (văn bản trang giả lập)


def _webform_pages():
    pages = [
        "Số hiệu gói thầu và số E-TBMT\nIB2600622367 - 00\nTên gói thầu\nMua sắm thiết bị\nMỤC LỤC",
    ] + ["Chương II. BẢNG DỮ LIỆU ĐẤU THẦU ..... 33"] * 5  # mục lục: phải bỏ qua
    pages += [
        "Chương I. CHỈ DẪN NHÀ THẦU",
        (
            "Chương II. BẢNG DỮ LIỆU ĐẤU THẦU\nE-CDNT 18.2\n1\nPP2600507468\nMáy X-quang di động\n12.000.000\n"
            "2\nPP2600507469\nMonitor 5 thông số\n3.000.000\nE-CDNT 18.4"
        ),
        "Chương III. TIÊU CHUẨN ĐÁNH GIÁ E-HSDT\nMục 1. Đánh giá tính hợp lệ",
        "Mục 2. Tiêu chuẩn đánh giá về năng lực và kinh nghiệm",
        "Mục 3. Tiêu chuẩn đánh giá về kỹ thuật",
        "Chương IV. BIỂU MẪU DỰ THẦU\nMẫu số 01A",
        "Mẫu số 02A ĐƠN DỰ THẦU",
        "Mẫu số 04A\nBẢO LÃNH DỰ THẦU",
        "Chương V. YÊU CẦU VỀ KỸ THUẬT",
        "Chương VI. ĐIỀU KIỆN CHUNG CỦA HỢP ĐỒNG",
        "Chương VII. ĐIỀU KIỆN CỤ THỂ CỦA HỢP ĐỒNG",
        "Phần 4. BIỂU MẪU HỢP ĐỒNG",
    ]
    return pages


def test_ban_do_trang_va_phan_lo():
    pages = _webform_pages()
    s = detect_sections(pages)
    assert s["chuong_2_ebdl"] == (7, 7)
    assert s["chuong_3_muc_2"] == (9, 9)
    assert s["chuong_4_mau_01"] == (11, 11)
    assert s["mau_04a"][0] == 13
    assert s["chuong_7_edkct"] == (16, 16)
    lots = extract_lots(pages, s["chuong_2_ebdl"])
    assert [(x["code"], x["name"], x["bid_security_vnd"]) for x in lots] == [
        ("PP2600507468", "Máy X-quang di động", "12.000.000"),
        ("PP2600507469", "Monitor 5 thông số", "3.000.000"),
    ]
    meta = parse_cover_metadata(pages[0])
    assert meta["ma_tbmt"] == "IB2600622367" and meta["ten_goi_thau"] == "Mua sắm thiết bị"


@pytest.mark.parametrize(
    "name,role",
    [
        ("Chương V DA4.docx", "chuong_5"),
        ("Mục 3 chương III DA4.docx", "muc_3"),
        ("Muc 4 chuong III.docx", "muc_4"),
        ("Chương V2511/Yeu cau ky thuat.docx", "chuong_5"),
        ("Chương VI.docx", "khac"),
        ("Bang gia.xlsx", "khac"),
    ],
)
def test_phan_loai_file_dinh_kem(tmp_path, name, role):
    p = tmp_path / name
    p.parent.mkdir(parents=True, exist_ok=True)
    assert classify_attachment(p) == role


# ---------------------------------------------------------------- cả gói


def test_parse_package(tmp_path):
    pkg_dir = tmp_path / "IB2600622367"
    pkg_dir.mkdir()
    make_text_pdf(pkg_dir / "Ho so moi thau.pdf", [["Cover page with some text content"]] * 2)
    cv = make_chuong_v_docx(tmp_path / "cv.docx").read_bytes()
    inner = make_zip(tmp_path / "inner.zip", {"Mục 3 chương III DA4.docx": cv})
    make_zip(
        pkg_dir / "File_IB2600622367.zip",
        {"Chương V DA4.docx": cv, "Chuong V.zip": inner.read_bytes(), "scan.pdf": make_scan_pdf(tmp_path / "s.pdf").read_bytes()},
    )
    out = tmp_path / "out"
    pkg = parse_package(pkg_dir, out)
    codes = {d.ma: d for d in pkg.documents}
    assert set(codes) == {"WF", "CV", "M3", "F1"}
    assert codes["F1"].trang_thai == CAN_OCR
    assert any("cần OCR" in w for w in pkg.warnings)
    assert len(pkg.spec_rows) == 12
    assert pkg.chunks["05_chuong_v_tskt"] and pkg.chunks["03_pham_vi_va_tieu_chuan"]
    assert "CV:1" in pkg.chunks["04_chuong_v_yeu_cau_chung"]
    files = write_outputs(pkg, out)
    assert (out / "chunks" / "05_chuong_v_tskt.md").read_text(encoding="utf-8").count("[CV:") > 10
    summary = json.loads((out / "package.json").read_text(encoding="utf-8"))
    assert summary["so_dong_tskt"] == 12
    lines = (out / "blocks.jsonl").read_text(encoding="utf-8").splitlines()
    ids = [json.loads(x)["block_id"] for x in lines]
    assert len(ids) == len(set(ids))  # block_id duy nhất trong gói
    assert len(files) == 10
    # chạy lại cho kết quả giống hệt (tất định)
    pkg2 = parse_package(pkg_dir, out)
    assert [b.block_id for d in pkg2.documents for b in d.blocks] == ids


def test_doc_dung_ban_docx_chuyen_doi_thu_cong(tmp_path):
    pkg_dir = tmp_path / "IB2600602040"
    pkg_dir.mkdir()
    make_text_pdf(pkg_dir / "Ho so moi thau.pdf", [["Cover page with some text content"]] * 2)
    cv = make_chuong_v_docx(tmp_path / "cv.docx").read_bytes()
    make_zip(pkg_dir / "File_IB2600602040.zip", {"Mục 3 - Chương 3.doc": b"\xd0\xcf\x11\xe0 doc cu"})
    out = tmp_path / "out"

    # chưa có bản chuyển đổi: vẫn báo chưa hỗ trợ
    m3 = {d.ma: d for d in parse_package(pkg_dir, out).documents}["M3"]
    assert m3.trang_thai == KHONG_HO_TRO

    (pkg_dir / "chuyen_doi").mkdir()
    (pkg_dir / "chuyen_doi" / "Mục 3 - Chương 3.docx").write_bytes(cv)
    pkg = parse_package(pkg_dir, out)
    m3 = {d.ma: d for d in pkg.documents}["M3"]
    assert m3.trang_thai == OK and m3.dinh_dang == "docx" and m3.blocks
    assert "chuyển đổi thủ công từ Mục 3 - Chương 3.doc" in m3.ghi_chu
    assert any("chuyển đổi thủ công" in w for w in pkg.warnings)
    assert pkg.chunks["03_pham_vi_va_tieu_chuan"]


# ---------------------------------------------------------------- hồi quy từ lần chạy thử 4 HSMT thật (01/12/2026)


@pytest.mark.parametrize(
    "text,kind",
    [
        ("*Thông số điện tim ECG", "bo_phan"),
        ("*Báo động:", "bo_phan"),
        ("Phần 2. YÊU CẦU VỀ KỸ THUẬT", "nhom"),
        ("Tính năng phần mềm xử lý máy trạm có tối thiểu các tính năng sau:", "bo_phan"),
        ("CÁC ĐIỀU KIỆN KHÁC", "nhom"),
    ],
)
def test_classify_line_hoi_quy(text, kind):
    assert classify_line(text)[0] == kind


@pytest.mark.parametrize(
    "text,unit",
    [("+ Bóng X-quang: 01 Cái", "cái"), ("+ Tấm: ≥ 01 Tấm", "tấm"), ("- Bóng loại V, công suất cao", ""),
     ("- Độ phân giải: ≥ 2.500 x 3.000 điểm ảnh", "điểm ảnh"), ("- Tốc độ in: 25, 50 mm/giây", "mm/giây"),
     ("- Hạn: trước ngày 31/12/2025", "")],
)
def test_don_vi_hoi_quy(text, unit):
    assert parse_operator_and_value(text)[3] == unit


def test_bo_phan_gach_ngang_co_dong_cong_theo_sau(tmp_path):
    import docx as _docx

    d = _docx.Document()
    t = d.add_table(rows=10, cols=2)
    t.rows[0].cells[1].text = "YÊU CẦU KỸ THUẬT"
    c = t.rows[1].cells[1]
    c.text = "- Tấm cảm biến phẳng nhận ảnh"
    for ln in ("+ Ứng dụng: Chụp X-quang tổng quát", "+ Kích thước điểm ảnh: ≤ 140µm",
               "- Máy chính kèm phụ kiện tiêu chuẩn: 01 bộ, phụ kiện tối thiểu bao gồm:", "+ Bộ sạc pin: 01 bộ"):
        c.add_paragraph(ln)
    p = tmp_path / "cv.docx"
    d.save(str(p))
    rows = {r.nguyen_van: r for r in extract_spec_rows(parse_document(p, "CV"))}
    assert "- Tấm cảm biến phẳng nhận ảnh" not in rows
    assert rows["+ Kích thước điểm ảnh: ≤ 140µm"].bo_phan == "Tấm cảm biến phẳng nhận ảnh"
    assert rows["+ Bộ sạc pin: 01 bộ"].bo_phan == "Máy chính kèm phụ kiện tiêu chuẩn"


def test_bang_3_cot_thong_so_gop_mot_o_ngat_dong_mem(tmp_path):
    """IB2600579327: "Hạng mục | Tên hàng hóa | Thông số", cả danh sách thông số trong một đoạn ngắt bằng <w:br/>."""
    import docx as _docx

    d = _docx.Document()
    t = d.add_table(rows=2, cols=3)
    for c, v in zip(t.rows[0].cells, ("Hạng mục số", "Tên hàng hóa", "Thông số kỹ thuật và các tiêu chuẩn")):
        c.text = v
    r = t.rows[1].cells
    r[0].text, r[1].text = "1", "Tủ ấm (tủ ấm lạnh)"
    run = r[2].paragraphs[0].add_run("I. YÊU CẦU CHUNG:")
    for ln in ("- Thiết bị mới 100%, sản xuất từ 2025 trở lại đây", "- Xuất xứ: EU, G7", "II. YÊU CẦU CẤU HÌNH",
               "- Máy chính: 01 cái", "III. YÊU CẦU KỸ THUẬT", "- Thể tích sử dụng ≥ 150 lít",
               "- Khoảng nhiệt độ có thể cài đặt từ 8oC đến 40oC"):
        run.add_break()
        run.add_text(ln)
    p = tmp_path / "cv.docx"
    d.save(str(p))
    doc = parse_document(p, "CV")
    rows = extract_spec_rows(doc)
    assert [x.nguyen_van for x in rows] == [
        "- Thiết bị mới 100%, sản xuất từ 2025 trở lại đây", "- Xuất xứ: EU, G7", "- Máy chính: 01 cái",
        "- Thể tích sử dụng ≥ 150 lít", "- Khoảng nhiệt độ có thể cài đặt từ 8oC đến 40oC"]
    v = {x.nguyen_van: x for x in rows}
    assert v["- Thể tích sử dụng ≥ 150 lít"].toan_tu == ">=" and v["- Máy chính: 01 cái"].nhom_yc == "cau_hinh"
    assert {x.bo_phan for x in rows} == {"Tủ ấm (tủ ấm lạnh)"}
    assert len({x.block_id for x in rows}) == 1  # block_id không đổi: vẫn là một khối ô bảng


def test_phu_luc_ky_thuat_xlsx(tmp_path):
    import openpyxl as _ox

    wb = _ox.Workbook()
    ws = wb.active
    ws.append(["STT", "Tên hàng hóa", "ĐVT", "Mã phần lô", "Ghi chú", "Yêu cầu kỹ thuật của E-HSMT"])
    ws.append([1, "Hóa chất ALT", "Hộp", "PP2600481358", "", "Thể tích ≥ 50 ml"])
    ws.append([2, "Hóa chất AST", "Hộp", "PP2600481359", "", "Dải đo: 3-1000 U/L"])
    p = tmp_path / "PLKT.xlsx"
    wb.save(str(p))
    d = parse_document(p, "CV2", "chuong_5")
    rows = extract_spec_rows(d)
    assert [(r.lot_code, r.bo_phan, r.toan_tu) for r in rows] == [
        ("PP2600481358", "Hóa chất ALT", ">="), ("PP2600481359", "Hóa chất AST", "bao_phu")]
    assert [r.lot_code for r in extract_spec_rows(d, selected_lots=["PP2600481359"])] == ["PP2600481359"]


def test_chuong_v_pdf_khong_bien_moi_khoi_thanh_thong_so(tmp_path):
    from bid_core.parser.models import Block, ParsedDocument

    d = ParsedDocument(ma="CV", ten_file="cv.pdf", duong_dan="cv.pdf", sha256="x", dinh_dang="pdf", vai_tro="chuong_5")
    texts = ["Phần 2. YÊU CẦU VỀ KỸ THUẬT", "Tên dự toán mua sắm: Mua vật tư 2026",
             "STT Danh mục hàng hóa Yêu cầu về cấu hình Đơn vị tính", "- Chất liệu: thép không gỉ", "Độ dày ≥ 2 mm"]
    d.blocks = [Block(block_id=f"CV:1.{i}", loai="doan", van_ban=t, trang=1) for i, t in enumerate(texts, 1)]
    rows = extract_spec_rows(d)
    assert [r.nguyen_van for r in rows] == ["- Chất liệu: thép không gỉ", "Độ dày ≥ 2 mm"]
    assert {r.lot_code for r in rows} == {"CHUNG"}


def test_meta_va_phan_lo_tren_cung_dong():
    page0 = ("Số hiệu gói thầu và số E-TBMT IB2600622367-00 Tên gói thầu Mua sắm thiết bị y tế "
             "Phát hành ngày 30/11/2026 Ban hành kèm theo quyết định 3619/QĐ\nMỤC LỤC")
    m = parse_cover_metadata(page0)
    assert m["ma_tbmt"] == "IB2600622367" and m["ten_goi_thau"] == "Mua sắm thiết bị y tế"
    assert m["ngay_phat_hanh"] == "30/11/2026" and m["quyet_dinh"] == "3619/QĐ"
    pages = [(
        "E-CDNT 18.2\nSTT Mã phần Tên phần Giá trị\n1 PP2600507468 Máy X-quang di động 12.000.000\n"
        "Hóa chất dùng cho máy\nPP2600507469 phân tích sinh hóa AU680\n3.000.000\nE-CDNT 18.4"
    )]
    lots = extract_lots(pages, (0, 0))
    assert [(x["name"], x["bid_security_vnd"]) for x in lots] == [
        ("Máy X-quang di động", "12.000.000"), ("Hóa chất dùng cho máy phân tích sinh hóa AU680", "3.000.000")]


def test_bo_chan_trang_co_so_trang_cung_dong():
    from bid_core.parser.pdf_reader import clean_page_text

    t = "Nội dung\nTài liệu được in từ Hệ thống e-GP tại địa chỉ https://muasamcong.mof.gov.vn 33"
    assert clean_page_text(t) == "Nội dung"


def test_hoi_quy_lan_2(tmp_path):
    import docx as _docx
    import openpyxl as _ox

    from bid_core.parser.models import Block, ParsedDocument

    # "- X" ở một hàng, các dòng "+" con ở các hàng sau
    d = _docx.Document()
    lines = ["YÊU CẦU KỸ THUẬT", "- Bảng điều khiển và hiển thị", "+ Hiển thị: LED hoặc LCD", "+ Chức năng: kV, mAs",
             "1 2 3", "- Cảnh báo ngưng thở"] + ["- Dòng: 1"] * 5
    t = d.add_table(rows=len(lines), cols=2)
    for i, ln in enumerate(lines):
        t.rows[i].cells[0].text = str(i + 1)
        t.rows[i].cells[1].text = ln
    p = tmp_path / "cv.docx"
    d.save(str(p))
    rows = {r.nguyen_van: r for r in extract_spec_rows(parse_document(p, "CV"))}
    assert "- Bảng điều khiển và hiển thị" not in rows and "1 2 3" not in rows
    assert rows["+ Hiển thị: LED hoặc LCD"].bo_phan == "Bảng điều khiển và hiển thị"
    assert rows["- Cảnh báo ngưng thở"].bo_phan == "Bảng điều khiển và hiển thị"  # "- X" không có "+" theo sau

    # Excel: mã phần chỉ ghi ở dòng phần (lô), dòng mặt hàng kế thừa
    wb = _ox.Workbook()
    ws = wb.active
    ws.append(["STT", "Mã hàng", "Tên hàng hóa", "Mã phần lô", "Yêu cầu kỹ thuật của E-HSMT"])
    ws.append([1, "H5001", "Lô 1", "PP2600481358", None])
    ws.append([None, "H5001.01", "Chất kiểm chứng mức 1", None, "≥ 1 tháng"])
    ws.append([None, "H5001.02", "Chất kiểm chứng mức 2", None, "≥ 1 tháng"])
    ws.append([2, "H5002", "Đầu côn", "PP2600481359", "Dung tích 200 µl"])
    px = tmp_path / "pl.xlsx"
    wb.save(str(px))
    assert [r.lot_code for r in extract_spec_rows(parse_document(px, "CV2"))] == [
        "PP2600481358", "PP2600481358", "PP2600481359"]

    # PDF: bỏ phần trước hàng tiêu đề bảng; "->" không phải toán tử
    doc = ParsedDocument(ma="CV", ten_file="cv.pdf", duong_dan="cv.pdf", sha256="x", dinh_dang="pdf", vai_tro="chuong_5")
    texts = ["- Hình thức lựa chọn nhà thầu: Đấu thầu rộng rãi", "- Ví dụ: ≥ 1920x1080p Độ phân giải",
             "STT Danh mục hàng hóa Yêu cầu về cấu hình Đơn vị tính", "- Chất liệu: thép", "- Ghi -> theo mẫu"]
    doc.blocks = [Block(block_id=f"CV:1.{i}", loai="doan", van_ban=t, trang=1) for i, t in enumerate(texts, 1)]
    got = extract_spec_rows(doc)
    assert [r.nguyen_van for r in got] == ["- Chất liệu: thép", "- Ghi -> theo mẫu"]
    assert got[1].toan_tu == "co"


def test_pdf_tach_gach_dau_dong_trong_mot_khoi():
    from bid_core.parser.models import Block, ParsedDocument

    doc = ParsedDocument(ma="CV", ten_file="cv.pdf", duong_dan="cv.pdf", sha256="x", dinh_dang="pdf", vai_tro="chuong_5")
    doc.blocks = [Block(block_id="CV:5.3", loai="doan", trang=5,
                        van_ban="- Kết hợp với sò đánh bóng - Sợi cước y tế dẻo, đàn hồi - Đường kính 2-3 mm")]
    got = [r.nguyen_van for r in extract_spec_rows(doc)]
    assert got == ["- Kết hợp với sò đánh bóng", "- Sợi cước y tế dẻo, đàn hồi", "- Đường kính 2-3 mm"]
