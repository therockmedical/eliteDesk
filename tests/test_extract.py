"""Trích yêu cầu (1.2–1.4, phần đầu 1.7, 1.8): dữ liệu `_parsed/` giả lập, không dùng HSMT thật."""

import json
import unicodedata
from pathlib import Path

import openpyxl
import pytest

from bid_core import extract
from bid_core.extract.cham import _so, cham
from bid_core.extract.co import tra_can_cu
from bid_core.extract.goi import load_goi
from bid_core.extract.quote import KHONG_KHOP, KHOP, KHOP_MO, match_text, verify_quote
from bid_core.paths import law_wiki_dir

ROOT = Path(__file__).resolve().parents[1]
P1 = "PP2600507468"

BLOCKS = [
    # (block_id, tai_lieu, văn bản, trang, bang, hang, cot)
    ("WF:35.12", "WF", "Nhà thầu phải nộp cùng với E-HSDT các tài liệu sau đây: bảo lãnh dự thầu.", 35, None, None, None),
    ("WF:35.13", "WF", "Thời hạn hiệu lực của E-HSDT là: ≥ 150 ngày, kể từ ngày có", 35, None, None, None),
    ("WF:35.14", "WF", "thời điểm đóng thầu.", 35, None, None, None),
    ("CV:1", "CV", "Chương V. YÊU CẦU VỀ KỸ THUẬT", None, None, None, None),
    ("CV:2", "CV", "- Công suất máy phát tia tối đa: ≥ 5 kW", None, 1, 2, 2),
    ("CV:3", "CV", "- Yêu cầu Xuất xứ (Máy chính): các nước thuộc nhóm G7", None, 1, 3, 2),
    ("CV:4", "CV", "- Có khả năng nâng cấp: cung lượng tim liên tục (Picco)", None, 1, 4, 2),
    ("CV:5", "CV", "- CPU: intel Core i5 hoặc tương đương", None, 1, 5, 2),
    ("CV:6", "CV", "- Bảo hành tối thiểu: 12 tháng kể từ ngày nghiệm thu", None, 1, 6, 2),
    ("CV:7", "CV", "Mẫu số 21C (File excel và Scan đính kèm)", None, None, None, None),
    ("CV:8", "CV", "BẢNG DỮ LIỆU DỰ THẦU VỀ MẶT KỸ THUẬT", None, None, None, None),
    ("CV:9", "CV", "STT", None, 2, 1, 1), ("CV:10", "CV", "Nội dung", None, 2, 1, 2),
    ("CV:11", "CV", "1", None, 2, 2, 1), ("CV:12", "CV", "Tên hàng hóa theo E-HSMT", None, 2, 2, 2),
    ("CV:13", "CV", "STT", None, 3, 1, 1), ("CV:14", "CV", "Yêu cầu đặc tính kỹ thuật Trong E-HSMT", None, 3, 1, 2),
    ("CV:15", "CV", "Đặc tính kỹ thuật trong E-HSDT", None, 3, 1, 3),
    ("CV:16", "CV", "Tài liệu tham chiếu trong E-HSDT", None, 3, 1, 4),
]
CHUNKS = {
    "01_e_bdl": ["WF:35.12", "WF:35.13", "WF:35.14"], "02_nang_luc_kinh_nghiem": [], "03_pham_vi_va_tieu_chuan": [],
    "04_chuong_v_yeu_cau_chung": ["CV:1", "CV:7", "CV:8", "CV:9", "CV:10", "CV:11", "CV:12", "CV:13", "CV:14",
                                  "CV:15", "CV:16"],
    "05_chuong_v_tskt": ["CV:2", "CV:3", "CV:4", "CV:5", "CV:6"], "06_e_dkct": [],
}


def _make_parsed(tmp_path: Path, blocks: list | None = None) -> Path:
    pkg = tmp_path / "IB2600622367"
    d = pkg / "_parsed"
    d.mkdir(parents=True)
    with open(d / "blocks.jsonl", "w", encoding="utf-8") as f:
        for bid, tl, txt, trang, bang, hang, cot in blocks or BLOCKS:
            row = {"tai_lieu": tl, "file": "Hồ sơ mời thầu.pdf" if tl == "WF" else "Chương V.docx", "block_id": bid,
                   "loai": "o_bang" if bang else "doan", "van_ban": txt}
            for k, v in (("trang", trang), ("bang", bang), ("hang", hang), ("cot", cot)):
                if v is not None:
                    row[k] = v
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    (d / "chunks.json").write_text(json.dumps(CHUNKS), encoding="utf-8")
    summary = {"parser_version": "1.1.0", "goi": "IB2600622367", "meta": {"ma_tbmt": "IB2600622367"},
               "phan_lo": [{"code": P1, "name": "Phần 1: Máy X-quang di động"}]}
    (d / "package.json").write_text(json.dumps(summary, ensure_ascii=False), encoding="utf-8")
    (d / "tskt_tho.csv").write_text("block_id,tham_so\nCV:2,Công suất\nCV:6,Bảo hành\n", encoding="utf-8-sig")
    return pkg


def _yc(bid, quote, nhom="ky_thuat", **kw):
    return {"block_id": bid, "quote": quote, "noi_dung": quote[:40], "nhom": nhom, "loai": "ky_thuat_cot_loi", **kw}


# ---------------------------------------------------------------- kiểm quote


def test_match_chinh_xac_va_chuan_hoa():
    st, sc, _a, _b = match_text("Công suất máy phát tia", "- Công suất  máy phát tia tối đa")
    assert st == KHOP and sc == 1.0
    assert match_text(unicodedata.normalize("NFD", "tối đa"), "tối đa: ≥ 5")[0] == KHOP
    assert match_text("“tương đương”", '"tương đương" hoặc')[0] == KHOP


def test_match_mo_va_khong_khop():
    src = "Cam kết cung cấp vật tư tiêu hao, phụ kiện thay thế trong thời gian ≥ 8 năm sau bán hàng."
    assert match_text("Cam kết cung cấp vật tư tiêu hao, phụ kiện thay thế trong thời gian ≥ 8 năm sau bán hang.",
                      src)[0] == KHOP_MO
    assert match_text("Cam kết cung cấp vật tư trong 10 năm", src)[0] == KHONG_KHOP


def test_quote_keo_sang_khoi_sau(tmp_path):
    goi = load_goi(_make_parsed(tmp_path))
    r = verify_quote("≥ 150 ngày, kể từ ngày có thời điểm đóng thầu", "WF:35.13", goi.theo_tai_lieu["WF"], goi.vi_tri)
    assert r.khop and r.block_id_cuoi == "WF:35.14"
    r = verify_quote("- Bảo hành tối thiểu: 12 tháng", "CV:2", goi.theo_tai_lieu["CV"], goi.vi_tri)
    assert r.trang_thai == KHONG_KHOP and r.block_id_goi_y == "CV:6"


# ---------------------------------------------------------------- chia lô, lưu, gộp


def test_prepare_chia_lo(tmp_path):
    pkg = _make_parsed(tmp_path)
    r = extract.prepare(pkg)
    ids = [x["id"] for x in r["lo"]]
    assert "05_chuong_v_tskt__1" in ids and not any(i.startswith("06_") for i in ids)
    md = Path(next(x["file"] for x in r["lo"] if x["id"] == "05_chuong_v_tskt__1")).read_text(encoding="utf-8")
    assert "[CV:2] - Công suất máy phát tia tối đa: ≥ 5 kW" in md
    r2 = extract.lo.chia_lo(load_goi(pkg), ngan_sach=60)
    assert len([x for x in r2 if x["chunk"] == "05_chuong_v_tskt"]) > 1


def test_save_lo_schema_loi_khong_luu(tmp_path):
    pkg = _make_parsed(tmp_path)
    extract.prepare(pkg)
    r = extract.save_lo(pkg, "05_chuong_v_tskt__1", {"khoi_da_doc": [], "yeu_cau": [{"block_id": "CV:2"}]})
    assert not r["ok"] and r["loi"]
    assert not (pkg / "_parsed/extract/llm/05_chuong_v_tskt__1.json").exists()


def _luu_tskt(pkg, sai_quote=False):
    data = {
        "model": "test", "khoi_da_doc": CHUNKS["05_chuong_v_tskt"],
        "yeu_cau": [
            _yc("CV:2", "- Công suất máy phát tia tối đa: ≥ 5 kW", phan_lo=P1,
                thong_so=[{"tham_so": "Công suất", "toan_tu": ">=", "gia_tri": "5", "don_vi": "kW",
                           "quote": "Công suất máy phát tia tối đa: ≥ 5 kW", "nhom_yc": "ky_thuat"}],
                trang_thai_quote="khop", needs_review=False),  # trường code: phải bị bỏ
            _yc("CV:3", "Xuất xứ (Máy chính): các nước thuộc nhóm G7", nhom="yeu_cau_chung", phan_lo=P1),
            _yc("CV:5", "CPU: intel Core i5 hoặc tương đương" if not sai_quote else "CPU: AMD Ryzen 5", phan_lo=P1),
        ],
        "co_phap_ly": [{"block_id": "CV:4", "loai_co": "nhan_hieu_cu_the", "quote": "(Picco)"}],
        "khong_phai_yeu_cau": [],
    }
    return extract.save_lo(pkg, "05_chuong_v_tskt__1", data)


def test_save_lo_bo_truong_code_va_bao_quote_sai(tmp_path):
    pkg = _make_parsed(tmp_path)
    extract.prepare(pkg)
    r = _luu_tskt(pkg, sai_quote=True)
    assert r["ok"] and r["so_quote_khong_khop"] == 1
    assert set(r["truong_code_da_bo"]) == {"trang_thai_quote", "needs_review"}
    assert r["so_khoi_chua_xac_nhan_doc"] == 0


def test_check_bat_bien_do_phu_co_va_xuat(tmp_path):
    pkg = _make_parsed(tmp_path)
    extract.prepare(pkg)
    _luu_tskt(pkg, sai_quote=True)
    r = extract.check(pkg)
    kq = json.loads((pkg / "_parsed/extract/ket_qua.json").read_text(encoding="utf-8"))
    by = {y["block_id"]: y for y in kq["yeu_cau"]}
    # bất biến: quote không khớp → needs_review
    assert by["CV:5"]["trang_thai_quote"] == KHONG_KHOP and by["CV:5"]["needs_review"]
    assert by["CV:2"]["trang_thai_quote"] == KHOP and not by["CV:2"]["needs_review"]
    assert by["CV:2"]["chunk"] == "05_chuong_v_tskt" and by["CV:2"]["id"].startswith("YC-")
    assert r["thong_ke"]["quote_khong_khop_ma_khong_needs_review"] == 0
    # 1.6: thông số có chuẩn hóa; 1.5: phương pháp đánh giá có trong kết quả (gói giả không có E-BDL → không rõ)
    ch = by["CV:2"]["thong_so"][0]["chuan_hoa"]
    assert (ch["trang_thai"], ch["min"], ch["don_vi"]) == ("so", 5000, "W")
    assert kq["phuong_phap_danh_gia"]["pham_vi_mvp"] == "khong_ro" and r["phuong_phap_danh_gia"]
    # độ phủ: dòng TSKT CV:6 chưa có yêu cầu → ưu tiên cao; lô chưa có kết quả được báo
    hang_doi = {h["block_id"]: h for h in kq["hang_doi_duyet"]}
    assert hang_doi["CV:6"]["uu_tien"] == "cao"
    assert "01_e_bdl__1" in r["thong_ke"]["lo_chua_co_ket_qua"]
    assert "WF:35.12" in hang_doi  # khối có "phải nộp" của lô chưa trích vẫn vào hàng đợi
    # cờ: G7, Picco (không "tương đương") cần xem; Intel có "tương đương" thì không gắn
    co = {(c["block_id"], c["loai_co"]): c for c in kq["co"]}
    assert co[("CV:3", "xuat_xu_cu_the")]["muc"] == "can_xem"
    assert co[("CV:4", "nhan_hieu_cu_the")]["muc"] == "can_xem"
    assert ("CV:5", "nhan_hieu_cu_the") not in co  # có "hoặc tương đương": không gắn cờ (16/12/2026)
    # xuất: TSKT_SO_SANH + mẫu 21C của HSMT
    assert r["mau_hsmt"] == "Mẫu số 21C"
    wb = openpyxl.load_workbook(pkg / "_parsed/extract/TSKT_SO_SANH.xlsx")
    assert wb.sheetnames[:4] == ["Can_xem", "Checklist_NopThau", "Audit_LamRo_HSMT", "TSKT_SoSanh"]
    # sheet đầu chỉ gồm việc người duyệt phải xem: yêu cầu needs_review, cờ chặn/cần xem, hàng đợi cao/trung bình
    cx = [row for row in wb["Can_xem"].iter_rows(min_row=2, values_only=True) if isinstance(row[0], int)]
    loai_bid = {(row[1], row[5].rsplit("[", 1)[-1].rstrip("]")) for row in cx}
    assert ("Yêu cầu cần duyệt", "CV:5") in loai_bid
    assert ("Cờ pháp lý", "CV:3") in loai_bid and ("Cờ pháp lý", "CV:4") in loai_bid
    assert ("Cờ pháp lý", "CV:5") not in loai_bid  # tham khảo: chỉ ở Audit_LamRo_HSMT
    assert ("Khối chưa gắn yêu cầu", "CV:6") in loai_bid
    assert ("Phương pháp đánh giá", "") in {(row[1], "") for row in cx}  # không rõ phương pháp → cần xem
    # cột quyết định có danh sách gợi ý nhưng vẫn cho gõ tự do ("Sửa: ...", "Hỏi CĐT: ...")
    dv = [d for d in wb["Can_xem"].data_validations.dataValidation if "I4" in d.sqref]
    assert dv and "Đúng" in dv[0].formula1 and "Hỏi CĐT" in dv[0].formula1 and not dv[0].showErrorMessage
    assert all(row[2] != "thấp" for row in cx)
    ts = wb["TSKT_SoSanh"]
    assert ts.cell(row=1, column=10).value == "Yêu cầu nguyên văn (E-HSMT)"
    assert any(row[5] == "Công suất" for row in ts.iter_rows(min_row=2, values_only=True))
    m = openpyxl.load_workbook(pkg / f"_parsed/extract/Mau21C_{P1}.xlsx").active
    vals = [c for row in m.iter_rows(values_only=True) for c in row if c]
    assert "Yêu cầu đặc tính kỹ thuật Trong E-HSMT" in vals and "Tên hàng hóa theo E-HSMT" in vals
    assert "- Công suất máy phát tia tối đa: ≥ 5 kW" in vals
    assert vals.count("- Bảo hành tối thiểu: 12 tháng kể từ ngày nghiệm thu") <= 1  # một dòng HSMT một dòng mẫu
    # 1.12: trang tóm tắt tự chứa
    html = (pkg / "_parsed/extract/TOM_TAT.html").read_text(encoding="utf-8")
    assert "Tầng C: sai là bị loại ngay" in html and "Xuất xứ cụ thể" in html and "<script" not in html


def test_mau_dap_ung_khong_co_so_mau(tmp_path):
    """HSMT tự đưa bảng chào đáp ứng mà không đặt "Mẫu số" (IB2600622133): nhận theo tiêu đề bảng; không lấy
    nhầm bảng đứng trước tiêu đề làm "thông tin chung"."""
    from bid_core.extract.xuat import tim_mau_dap_ung

    blocks = [b for b in BLOCKS if b[4] != 2]
    blocks = [("CV:7", "CV", "BẢNG CHÀO ĐÁP ỨNG THÔNG SỐ KỸ THUẬT", None, None, None, None) if b[0] == "CV:7" else b
              for b in blocks if b[0] != "CV:8"]
    blocks.insert(blocks.index(next(b for b in blocks if b[0] == "CV:7")),
                  ("CV:6a", "CV", "Số kênh: ≥ 7.400.000 kênh", None, 9, 1, 1))  # bảng KCL đứng trước tiêu đề
    mau = tim_mau_dap_ung(load_goi(_make_parsed(tmp_path, blocks)))
    assert mau and mau["ten_mau"] == "Bảng chào đáp ứng thông số kỹ thuật"
    assert mau["thong_tin_chung"] == []
    assert mau["cot"][1] == "Yêu cầu đặc tính kỹ thuật Trong E-HSMT"


def test_do_phu_dong_tskt_llm_xep_khong_phai_yeu_cau(tmp_path):
    """Dòng TSKT regex mà LLM xếp "không phải yêu cầu" (tiêu đề nhóm "...: tối thiểu có") vẫn vào hàng đợi,
    nhưng ưu tiên trung bình, không lẫn với dòng TSKT bị bỏ sót (cao)."""
    from bid_core.extract.kiem import kiem_do_phu

    goi = load_goi(_make_parsed(tmp_path))
    hd = {h["block_id"]: h for h in kiem_do_phu(goi, [], {"CV:2"}, {"CV:2", "CV:6"}, {"CV:2", "CV:6"})}
    assert hd["CV:2"]["uu_tien"] == "trung_binh" and "không phải yêu cầu" in hd["CV:2"]["ly_do"]
    assert hd["CV:6"]["uu_tien"] == "cao"


def test_can_cu_tra_law_wiki():
    if not (law_wiki_dir() / "wiki").is_dir():
        pytest.skip("chưa có submodule law-wiki")
    cc = tra_can_cu("nhan_hieu")
    assert cc and all(x["da_doi_chieu"] for x in cc)
    assert "hoặc tương đương" in cc[0]["nguyen_van"] and "Điều 26 NĐ 214/2025" in cc[0]["trich_dan"]
    assert tra_can_cu("giay_phep_ban_hang")[0]["trang_thai"] in ("active", "amended")



def test_co_khac_co_can_cu(tmp_path):
    """Cờ LLM loại "khac" luôn có căn cứ đã kiểm (Mục 7.2 E-CDNT; địa bàn → hạn chế cạnh tranh)."""
    if not (law_wiki_dir() / "wiki").is_dir():
        pytest.skip("chưa có submodule law-wiki")
    from bid_core.extract.co import lap_co

    goi = load_goi(_make_parsed(tmp_path))
    ds = lap_co(goi, [
        {"loai_co": "khac", "block_id": "CV:6", "quote": "Bảo hành tối thiểu: 12 tháng kể từ ngày nghiệm thu",
         "giai_thich": "lệch E-BDL"},
        {"loai_co": "khac", "block_id": "CV:2", "quote": "Có văn phòng đại diện tại tỉnh", "giai_thich": "địa bàn"},
    ])
    khac = {c["block_id"]: c for c in ds if c["loai_co"] == "khac"}
    assert khac["CV:6"]["can_cu_da_kiem"] and "7.2" in khac["CV:6"]["can_cu"][0]["trich_dan"]
    assert khac["CV:2"]["can_cu_da_kiem"] and "Điều 26" in khac["CV:2"]["can_cu"][0]["trich_dan"]


# ---------------------------------------------------------------- chấm golden


def test_so_viet_nam():
    assert _so("2.500 x 3.000") == [2500.0, 3000.0]
    assert _so("5,5") == [5.5] and _so("16.500.000") == [16500000.0]


def test_cham_golden():
    kq = {"yeu_cau": [
        {"block_id": "CV:2", "noi_dung": "x", "thong_so": [{"tham_so": "a", "toan_tu": ">=", "gia_tri": "5"}]},
        {"block_id": "CV:9", "noi_dung": "y", "thong_so": [{"tham_so": "b", "toan_tu": "<=", "gia_tri": "140"}]},
    ], "hang_doi_duyet": [{"block_id": "CV:7"}], "co": [{"block_id": "CV:3"}], "thong_ke": {}}
    golden = {
        "yeu_cau": [{"block_id": "CV:2", "loai": "ky_thuat_cot_loi"}, {"block_id": "CV:7", "loai": "bat_buoc"},
                    {"block_id": "CV:8", "loai": "bat_buoc"}],
        "thong_so": [{"block_id": "CV:2", "toan_tu": ">=", "gia_tri": "5"},
                     {"block_id": "CV:9", "toan_tu": ">=", "gia_tri": "140"}],
        "co": [{"block_id": "CV:3"}, {"block_id": "CV:4"}],
    }
    r = cham(kq, golden)
    assert r["recall_yeu_cau_llm"] == round(1 / 3, 4)
    assert r["recall_yeu_cau_sau_hang_doi"] == round(2 / 3, 4)
    assert r["recall_loai_tru_va_cot_loi_llm"] == 1.0
    assert r["thong_so"] == {"golden": 2, "bat_duoc": 2, "sai": 1, "ty_le_sai": 0.5}
    assert r["co"]["golden"] == 2 and r["co"]["bat_duoc"] == 1


def test_cham_lech_khoi_lien_ke():
    """Chốt 10/12/2026: máy trích cùng nội dung ở khối liền kề vẫn tính bắt được, báo riêng số lệch khối."""
    kq = {"yeu_cau": [
        {"block_id": "M3:44", "quote": "Có biện pháp an toàn lao động, phòng cháy chữa cháy", "noi_dung": "x"},
        {"block_id": "CV:20", "quote": "Bảo hành 24 tháng", "noi_dung": "y"},
    ], "hang_doi_duyet": [], "co": [{"block_id": "WF:36.1"}], "thong_ke": {}}
    golden = {"yeu_cau": [
        {"block_id": "M3:45", "quote": "biện pháp an toàn lao động, phòng cháy chữa cháy", "loai": "dieu_kien_loai_tru"},
        {"block_id": "CV:21", "quote": "Hàng hóa mới 100%", "loai": "bat_buoc"},  # liền kề nhưng khác nội dung
        {"block_id": "CV:30", "quote": "Bảo hành 24 tháng", "loai": "bat_buoc"},  # cùng nội dung nhưng xa
    ], "thong_so": [], "co": [{"block_id": "WF:36.3"}]}
    vi_tri = {"M3:44": ("M3", 44), "M3:45": ("M3", 45), "CV:20": ("CV", 20), "CV:21": ("CV", 21),
              "CV:30": ("CV", 30), "WF:36.1": ("WF", 100), "WF:36.3": ("WF", 102)}
    r = cham(kq, golden, vi_tri)
    assert r["recall_yeu_cau_llm"] == round(1 / 3, 4)
    assert r["recall_yeu_cau_llm_dung_khoi"] == 0.0
    assert r["recall_loai_tru_va_cot_loi_llm"] == 1.0
    assert r["lech_khoi"] == {"yeu_cau": 1, "co": 1}
    assert r["co"]["bat_duoc"] == 1
    assert cham(kq, golden)["lech_khoi"] == {"yeu_cau": 0, "co": 0}  # không có thứ tự khối: chấm đúng block_id


def test_cham_khoi_thay_the():
    """Chốt 16/12/2026: cùng nội dung ở hai chỗ HSMT tính một lần; golden ghi `M4:27|WF:75.1`."""
    kq = {"yeu_cau": [{"block_id": "WF:75.1", "quote": "bảo trì", "noi_dung": "bảo trì 36 tháng"}],
          "hang_doi_duyet": [], "co": [], "thong_ke": {}}
    golden = {"yeu_cau": [{"block_id": "M4:27|WF:75.1", "quote": "bảo trì", "loai": "bat_buoc"},
                          {"block_id": "M4:32|WF:75.2", "quote": "bóng phát tia", "loai": "bat_buoc"}],
              "thong_so": [], "co": []}
    r = cham(kq, golden)
    assert r["recall_yeu_cau_llm"] == 0.5
    assert r["chi_tiet"]["trich_them_ngoai_golden"] == []


def test_cham_chuan_hoa_lai_khong_dung_ban_luu():
    """ket_qua.json cũ lưu chuan_hoa còn dính sai số; bộ chấm chuẩn hóa lại bằng code hiện hành."""
    cu = {"trang_thai": "khong_so_duoc", "toan_tu": "=", "min": None, "max": None, "danh_sach": None,
          "don_vi": None, "dai_luong": None, "ghi_chu": []}
    kq = {"yeu_cau": [{"block_id": "CV:566", "noi_dung": "x", "thong_so": [
        {"tham_so": "Chiều dài", "toan_tu": "=", "gia_tri": "1315 ±≤2%", "don_vi": "mm", "chuan_hoa": cu}]}],
        "hang_doi_duyet": [], "co": [], "thong_ke": {}}
    golden = {"yeu_cau": [], "co": [], "thong_so": [
        {"block_id": "CV:566", "tham_so": "Chiều dài", "toan_tu": "=", "gia_tri": "1315", "don_vi": "mm"}]}
    assert cham(kq, golden)["thong_so"]["sai"] == 0


def test_cham_co_thua():
    """Cờ máy gắn mà golden không có (kể cả khối liền kề) là ứng viên cờ sai."""
    kq = {"yeu_cau": [], "hang_doi_duyet": [], "thong_ke": {}, "co": [
        {"block_id": "WF:36.1", "loai_co": "nhan_hieu", "muc": "can_xem"},
        {"block_id": "CV:10", "loai_co": "xuat_xu", "muc": "tham_khao"},
        {"block_id": "CV:10", "loai_co": "xuat_xu", "muc": "tham_khao"},
        {"block_id": "CV:30", "loai_co": "xuat_xu", "muc": "tham_khao"},  # cùng loại: gộp một nhóm
        {"block_id": "CV:40", "loai_co": "khac", "muc": "can_xem"},
        {"block_id": "CV:50", "loai_co": "khac", "muc": "can_xem"}]}
    golden = {"yeu_cau": [], "thong_so": [], "co": [{"block_id": "WF:36.2", "co": "x", "muc": "Cần xem"}]}
    vi_tri = {"WF:36.1": ("WF", 1), "WF:36.2": ("WF", 2), "CV:10": ("CV", 10)}
    r = cham(kq, golden, vi_tri)
    assert r["co"]["thua"] == 3 and r["co"]["thua_theo_muc"] == {"chan": 0, "can_xem": 2, "tham_khao": 1}
    assert r["chi_tiet"]["co_thua"][0]["cac_khoi"] == ["CV:10", "CV:30"]


def test_cham_thong_so_sau_chuan_hoa():
    """Golden CV:76 ghi 5,5 giờ, LLM trích nguyên văn '5 giờ 30 phút': không còn tính là sai (1.6)."""
    kq = {"yeu_cau": [{"block_id": "CV:76", "noi_dung": "x", "thong_so": [
        {"tham_so": "Thời gian hoạt động pin", "toan_tu": ">=", "gia_tri": "5 giờ 30 phút", "don_vi": "giờ"}]}],
        "hang_doi_duyet": [], "co": [], "thong_ke": {},
        "phuong_phap_danh_gia": {"ky_thuat": {"gia_tri": "dat_khong_dat"}, "tai_chinh": {"gia_tri": "gia_thap_nhat"},
                                 "mo_ta": "Kỹ thuật: Đạt/không đạt; Tài chính: Giá thấp nhất"}}
    golden = {"yeu_cau": [], "co": [], "phuong_phap": "Giá thấp nhất; kỹ thuật đạt/không đạt",
              "thong_so": [{"block_id": "CV:76", "tham_so": "P1 — Thời gian hoạt động pin", "toan_tu": ">=",
                            "gia_tri": "5,5", "don_vi": "giờ"}]}
    r = cham(kq, golden)
    assert r["thong_so"]["sai"] == 0
    assert r["phuong_phap_danh_gia"]["dung"]


def test_duyet_hai_chieu_giu_quyet_dinh_va_nhap_sqlite(tmp_path):
    from bid_core.extract import duyet

    pkg = _make_parsed(tmp_path)
    extract.prepare(pkg)
    _luu_tskt(pkg, sai_quote=True)
    extract.check(pkg)
    f = pkg / "_parsed/extract/TSKT_SO_SANH.xlsx"
    wb = openpyxl.load_workbook(f)
    ws = wb["Can_xem"]
    assert ws.cell(row=3, column=10).value == "Mã dòng (code)"
    ma = {ws.cell(row=r, column=10).value: r for r in range(4, ws.max_row + 1)}
    assert "co:CV:3|xuat_xu_cu_the" in ma and "khoi:CV:6" in ma and "pp" in ma
    assert any(m.startswith("yc:CV:5|") for m in ma)  # mã yêu cầu theo block_id + nguyên văn, không theo số thứ tự
    ws.cell(row=ma["co:CV:3|xuat_xu_cu_the"], column=9).value = "Hỏi CĐT: xuất xứ áp dụng cho phụ kiện?"
    ws.cell(row=ma["khoi:CV:6"], column=9).value = "Sai"
    wb.save(f)
    # chạy lại bảng: quyết định giữ theo mã dòng
    extract.check(pkg)
    qd = {q["ma"]: q for q in duyet.doc_quyet_dinh(f)}
    assert qd["co:CV:3|xuat_xu_cu_the"]["hanh_dong"] == "hoi_cdt"
    assert qd["co:CV:3|xuat_xu_cu_the"]["noi_dung"] == "xuất xứ áp dụng cho phụ kiện?"
    assert qd["khoi:CV:6"]["hanh_dong"] == "sai"
    # nhập SQLite: lần 2 không ghi trùng
    db = tmp_path / "bid.sqlite3"
    r = duyet.nhap(pkg, db)
    assert r["ghi_moi"] == 2 and r["theo_hanh_dong"] == {"hoi_cdt": 1, "sai": 1}
    assert duyet.nhap(pkg, db)["ghi_moi"] == 0
    import sqlite3

    rows = sqlite3.connect(db).execute("SELECT dong_id, hanh_dong FROM nhat_ky WHERE bang='can_xem'").fetchall()
    assert sorted(h for _, h in rows) == ["hoi_cdt", "sai"] and all(d.count(":") >= 2 for d, _ in rows)
    # Người duyệt điền vào bản sao tên khác: đọc từ đó và chép sang TSKT_SO_SANH.xlsx
    ban = pkg / "_parsed/extract/TSKT-da-dien.xlsx"
    wb = openpyxl.load_workbook(f)
    wb["Can_xem"].cell(row=ma["pp"], column=9).value = "Đúng"
    wb.save(ban)
    r = duyet.nhap(pkg, db, "KD", ban)
    assert r["ghi_moi"] == 1 and r["chep_sang_tskt"]["da_chep"] == 3 and not r["chep_sang_tskt"]["ma_khong_co"]
    assert {q["ma"]: q["hanh_dong"] for q in duyet.doc_quyet_dinh(f)}["pp"] == "dung"


@pytest.mark.parametrize("o,ky_vong", [
    ("Đúng", ("dung", "")), ("đúng", ("dung", "")), ("Sửa: ≥ 6 kW", ("sua", "≥ 6 kW")),
    ("Hỏi CĐT: có cần CO không", ("hoi_cdt", "có cần CO không")), ("bỏ qua", ("khac", "bỏ qua")),
])
def test_phan_tich_quyet_dinh(o, ky_vong):
    from bid_core.extract.duyet import phan_tich

    assert phan_tich(o) == ky_vong


def test_gop_co_cung_loai():
    """Chốt 16/12/2026: cờ cùng loại, cùng mức gộp một cờ kèm `cac_khoi`; "khac" và khác mức giữ riêng."""
    from bid_core.extract.co import _gop_cung_loai

    ds = [{"block_id": b, "loai_co": loai, "muc": muc, "de_xuat_lam_ro": ""} for b, loai, muc in [
        ("CV:9", "xuat_xu_cu_the", "can_xem"), ("CV:2", "xuat_xu_cu_the", "can_xem"),
        ("CV:5", "nhan_hieu_cu_the", "tham_khao"), ("CV:4", "nhan_hieu_cu_the", "can_xem"),
        ("CV:6", "khac", "can_xem"), ("CV:7", "khac", "can_xem")]]
    out = _gop_cung_loai(ds, {f"CV:{i}": i for i in range(10)})
    assert [c["block_id"] for c in out] == ["CV:2", "CV:4", "CV:5", "CV:6", "CV:7"]
    assert out[0]["cac_khoi"] == ["CV:2", "CV:9"]


def test_gop_co_xuat_xu_giu_moi_nhom_nuoc():
    """IB2600622118 (phản hồi 22/12/2026): G7 ở Phần 1–2, EU/UK ở Phần 3–5, OECD ở phần khác: cờ gộp phải nêu đủ."""
    from bid_core.extract.co import _gop_cung_loai

    ds = [{"block_id": b, "loai_co": "xuat_xu_cu_the", "muc": "can_xem", "de_xuat_lam_ro": "", "giai_thich": "x",
           "chi_tiet": n} for b, n in [("CV:2", ["G7"]), ("CV:5", ["EU", "UK"]), ("CV:8", ["OECD"]),
                                         ("CV:9", ["OECD"])]]
    out = _gop_cung_loai(ds, {f"CV:{i}": i for i in range(10)})
    assert len(out) == 1 and out[0]["cac_khoi"] == ["CV:2", "CV:5", "CV:8", "CV:9"]
    g = out[0]["giai_thich"]
    assert "G7 (CV:2)" in g and "EU/UK (CV:5)" in g and "OECD (CV:8, CV:9)" in g and "chi_tiet" not in out[0]
    # nhãn hiệu: cờ gộp nêu đúng tên theo khối (IB2600622367: "Win dow" CV:81, "Picco" CV:132)
    nh = [{"block_id": b, "loai_co": "nhan_hieu_cu_the", "muc": "can_xem", "de_xuat_lam_ro": "y", "giai_thich": "x",
           "chi_tiet": [t]} for b, t in [("CV:81", "Win dow"), ("CV:132", "Picco")]]
    o = _gop_cung_loai(nh, {"CV:81": 81, "CV:132": 132})[0]
    assert "Win dow (CV:81)" in o["giai_thich"] and "Picco (CV:132)" in o["giai_thich"] and "Picco" in o["de_xuat_lam_ro"]


def test_danh_sach_roi_khong_phai_dai():
    """LLM ghi bao_phu cho "27G, 30G" (danh sách) thì code sửa thành co; dải "0,1 – 25" giữ nguyên."""
    from bid_core.extract.kiem import _la_danh_sach_roi

    assert _la_danh_sach_roi({"toan_tu": "bao_phu", "gia_tri": "27G, 30G"})
    assert _la_danh_sach_roi({"toan_tu": "bao_phu", "gia_tri": '23Gx1", 25Gx1"'})
    assert not _la_danh_sach_roi({"toan_tu": "bao_phu", "gia_tri": "0,1 – 25 mA"})
    assert not _la_danh_sach_roi({"toan_tu": "bao_phu", "gia_tri": "40-110"})
    assert not _la_danh_sach_roi({"toan_tu": "bao_phu", "gia_tri": "0,5"})
    assert not _la_danh_sach_roi({"toan_tu": "co", "gia_tri": "25, 50"})


def test_cau_dan_da_phu_khong_vao_hang_doi():
    """Phản hồi 1.16 (22/12/2026): câu dẫn "…: tối thiểu có" có ý con đã trích thì không đưa vào Can_xem."""
    from types import SimpleNamespace as NS

    from bid_core.extract.kiem import _cau_dan_da_phu

    vb = {"CV:86": "Gì đó", "CV:87": "9. Các thông số Doppler màu: tối thiểu có", "CV:88": "- Tốc độ ≥ 20",
          "CV:111": "Yêu cầu chi tiết về Tính năng ưu việt/ vượt trội", "CV:112": "- Tính năng A",
          "WF:59.1": "nhà thầu nộp các tài liệu như sau:", "WF:59.2": "- Tờ khai thuế",
          "CV:13.17": "- Đối với TBYT có yêu cầu chứng chỉ Iso 13485, phải cung cấp đầy đủ các chứng từ sau:",
          "CV:13.18": "+ Bản kết quả phân loại"}
    ds = [NS(block_id=b) for b in vb]
    goi = NS(khoi={b: NS(van_ban=t, tai_lieu="d") for b, t in vb.items()}, theo_tai_lieu={"d": ds},
             vi_tri={b: i for i, b in enumerate(vb)})
    phu = {"CV:88", "CV:112", "CV:13.18"}
    assert _cau_dan_da_phu(goi, "CV:87", phu, set())
    assert _cau_dan_da_phu(goi, "CV:111", phu, {"CV:111"})  # tiêu đề ngắn LLM xếp không phải yêu cầu
    assert not _cau_dan_da_phu(goi, "CV:111", phu, set())
    assert not _cau_dan_da_phu(goi, "WF:59.1", phu, set())  # ý con chưa trích: vẫn phải xem (IB2600622118)
    assert not _cau_dan_da_phu(goi, "CV:13.17", phu, set())  # câu dẫn có "phải" là nghĩa vụ (golden 594240)
