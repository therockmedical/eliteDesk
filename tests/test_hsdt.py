import json

import pytest
from docx import Document
from openpyxl import load_workbook
from reportlab.pdfgen import canvas

from bid_core import boc_tach, goi_nop, hsdt

BLOCKS = [("CV", "Mở đầu chương", {}), ("CV", "Mẫu số 9A", {}), ("CV", "Kê khai nhà thầu", {}),
          ("CV", "STT", {"bang": 1, "hang": 1, "cot": 1}), ("CV", "Mã số thuế", {"bang": 1, "hang": 1, "cot": 2}),
          ("CV", "(1)", {"bang": 1, "hang": 2, "cot": 1}), ("CV", "(2)", {"bang": 1, "hang": 2, "cot": 2}),
          ("CV", "vn01...", {"bang": 1, "hang": 3, "cot": 2}), ("CV", "Ghi chú: ghi rõ", {}),
          ("CV", "Mẫu số 9B", {}), ("CV", "Chúng tôi cam kết giao hàng.", {}), ("CV", "Kết thúc chương", {}),
          ("CV", "Hiệu lực E-HSDT ≥ 150 ngày", {})]


def _dong(i, viec, tt, kq, **k):
    return {"id": i, "nhom": "ky_thuat", "noi_dung": i, "nguyen_van": f"yêu cầu {i}", "gia_tri_chao": "120 phút",
            "bang_chung": [], "viec": viec, "trang_thai": tt, "ket_qua": kq, "ly_do": "lý do", **k}


@pytest.fixture
def goi(tmp_path):
    g = tmp_path / "HSMT-HSDT" / "IB1"
    (g / "_parsed" / "extract").mkdir(parents=True)
    ds = [{"tai_lieu": t, "file": "Chuong V.docx", "block_id": f"{t}:{i}", "van_ban": v, **k}
          for i, (t, v, k) in enumerate(BLOCKS, 1)]
    (g / "_parsed" / "blocks.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in ds), encoding="utf-8")
    (g / "_parsed" / "chunks.json").write_text("{}", encoding="utf-8")
    (g / "_parsed" / "package.json").write_text(json.dumps(
        {"meta": {"ma_tbmt": "IB1"}, "phan_lo": [{"code": "P1", "name": "Phần 1: Máy thử"}]}), encoding="utf-8")
    d = Document()
    for x in ds:
        if "bang" not in x:
            d.add_paragraph(x["van_ban"])
    d.save(str(g / "Chuong V.docx"))
    yc = lambda i, nhom, **k: {"id": i, "nhom": nhom, "loai": "bat_buoc", "noi_dung": i, "quote": i, "block_id": "CV:1", **k}
    (g / "_parsed" / "extract" / "ket_qua.json").write_text(json.dumps({"ma_tbmt": "IB1", "yeu_cau": [
        yc("YC-1", "ho_so_nop"), yc("YC-2", "bao_dam_du_thau"), yc("YC-3", "ky_thuat", phan_lo="P1"),
        yc("YC-4", "hop_dong"), yc("YC-5", "hop_le"), yc("YC-6", "hop_le")]}), encoding="utf-8")
    return g


@pytest.fixture
def kh(tmp_path):
    d = tmp_path / "data" / "hsdt"
    d.mkdir(parents=True)
    c = canvas.Canvas(str(d / "spec.pdf"))
    c.drawString(40, 700, "Operating time 120 minutes")
    c.drawString(40, 600, "Specifications of the test unit X1")
    c.save()
    may = {"ten": "Máy thử", "model": "X1", "hang": "H", "xuat_xu": "Đức", "so_luong": 1.0, "don_vi": "bộ",
           "may_chinh": True, "vai_tro": "máy chính", "bang_chung": ["spec.pdf tr.1 (hãng)"]}
    (d / "chao.json").write_text(json.dumps({"ma_tbmt": "IB1", "ma_phan": "P1", "cau_hinh": [may], "dap_ung": [
        _dong("YC-3.1", "xong", "co", "dap_ung", bang_chung=['spec.pdf tr.1: "Operating time 120 minutes"']),
        _dong("YC-3.2", "bang_chung", "chua_co_bang_chung", "can_lam_ro", gia_dinh="tạm coi đạt")],
        "khac_ban_khoa": {"phien_ban": None}}), encoding="utf-8")
    k = {"ma_tbmt": "IB1", "nha_thau": {"Mã số thuế": "0100"}, "phan": {"P1": {"chao": "chao.json"}},
         "tai_lieu": [
             {"ma": "A", "ten": "Mẫu 9A", "loai": "tu_cach_hop_le", "thu_muc": "I/A", "yeu_cau": ["YC-1"],
              "mau": {"tu": "CV:2", "den": "CV:9", "dang": "xlsx", "ten": "Mau 9A"}},
             {"ma": "B", "ten": "Mẫu 9B", "loai": "ky_thuat", "thu_muc": "I/B", "yeu_cau": [],
              "mau": {"tu": "CV:10", "den": "CV:11", "dang": "docx", "ten": "Mau 9B"}},
             {"ma": "C", "ten": "Bảo lãnh", "loai": "bao_dam_du_thau", "thu_muc": "I/C", "yeu_cau": ["YC-2"],
              "gia_dinh": "coi như đủ"},
             {"ma": "D", "ten": "Catalogue", "loai": "ky_thuat", "thu_muc": "II/D", "yeu_cau": ["YC-5"],
              "file": [{"nguon": "spec.pdf"}]},
             {"ma": "E", "ten": "Thuyết minh", "loai": "ky_thuat", "thu_muc": "II/E", "yeu_cau": [], "phan": "P1",
              "mau": {"dang": "thuyet_minh", "ten": "Thuyet minh"}}],
         "webform": [{"mau": "02A", "o": "Hiệu lực", "gia_tri": "150 ngày", "block_id": "CV:13"},
                     {"mau": "02A", "o": "Giá dự thầu"}],
         "khong_ap_dung": [{"yeu_cau": ["YC-6"], "ly_do": "chỉ cho nhà sản xuất"}],
         "bien_phap": [{"tieu_de": "Giao hàng", "doan": ["Giao tại [cần điền]."]}]}
    return k, d


def _lap(goi, kh):
    k, d = kh
    (d / "ke-hoach.json").write_text(json.dumps(k, ensure_ascii=False), encoding="utf-8")
    return hsdt.lap(goi, d / "ke-hoach.json", d / "ra")


def _bang(f, sheet):
    wb = load_workbook(f)
    rows = list(wb[sheet].iter_rows(values_only=True))
    return [dict(zip(rows[0], r, strict=True)) for r in rows[1:]]


def test_lap_ca_bo(goi, kh):
    r = _lap(goi, kh)
    assert r["loi"] == [] and r["chua_xep"] == [] and r["so_file"] == 4
    mt = {m["Mã YC"]: m for m in _bang(r["tong_hop"], "Ma_tran")}
    assert mt["YC-3.1"]["Trạng thái"].startswith("Đáp ứng")
    assert "chưa có bằng chứng" in mt["YC-3.2"]["Trạng thái"] and mt["YC-3.2"]["Giả định đang dùng"] == "tạm coi đạt"
    # giả định "coi như đủ" không đổi được trạng thái
    assert mt["YC-2"]["Trạng thái"] == "Còn thiếu" and mt["YC-2"]["Bằng chứng / file"] == "chưa có bằng chứng"
    assert mt["YC-4"]["Trạng thái"].startswith("Thực hiện khi có hợp đồng")
    assert mt["YC-6"]["Trạng thái"] == "Không áp dụng"
    can = _bang(r["tong_hop"], "Can_bo_sung")
    assert can[0]["Mã"] == "C"  # không sửa được sau đóng thầu thì đứng đầu
    assert can[-1]["Khắc phục được qua làm rõ?"] == "Được bổ sung"
    b10 = _bang(r["tong_hop"], "WF_10B")[0]
    assert (b10["Ký mã hiệu"], b10["Nhãn hiệu"]) == ("X1", "[cần điền]")
    assert any("chưa khóa" in x for x in r["chua_duoc_nop"])
    assert not any("spec.pdf" in x for x in r["chua_duoc_nop"])


def test_mau_cua_hsmt(goi, kh):
    _lap(goi, kh)
    mau = kh[1] / "ra" / "mau"
    o = [[c for c in r] for r in load_workbook(mau / "Mau 9A.xlsx").active.iter_rows(values_only=True)]
    assert ["STT", "Mã số thuế"] in o and [None, "0100"] in o
    assert not any("vn01" in str(c) for r in o for c in r)
    chu = [p.text for p in Document(str(mau / "Mau 9B.docx")).paragraphs]
    assert chu == ["Mẫu số 9B", "Chúng tôi cam kết giao hàng."]
    tm = Document(str(mau / "Thuyet minh.docx"))
    b = [[c.text for c in r.cells] for t in tm.tables for r in t.rows]
    assert ["Yêu cầu YC-3.1", "120 phút", "TL1 tr.1"] in b
    chu = [p.text for p in tm.paragraphs]
    assert "TL1: spec.pdf" in chu and not any("NỘI BỘ" in x for x in chu)
    assert not any(r[0] == "Yêu cầu YC-3.2" and "120" in " ".join(r) for r in b)


def test_diem_chan_so_luu_hanh_vao_viec_phai_xong(goi, kh):
    from bid_core import luu_hanh

    k, d = kh
    luu_hanh.lap_phieu([d / "chao.json"], d / "luu-hanh.json")
    k["luu_hanh"] = "luu-hanh.json"
    assert "Số lưu hành, P1 Máy thử: Số lưu hành: chưa có bằng chứng" in _lap(goi, kh)["chua_duoc_nop"]


def test_yeu_cau_bi_bo_quen(goi, kh):
    kh[0]["khong_ap_dung"] = []
    r = _lap(goi, kh)
    assert r["chua_xep"] == ["YC-6"] and any(x.startswith("YC-6") for x in r["chua_duoc_nop"])


def test_ke_hoach_sai_thi_khong_ghi(goi, kh):
    k, d = kh
    k["webform"][0]["gia_tri"] = "180 ngày"
    k["webform"][1]["gia_tri"] = "5 tỷ"
    k["tai_lieu"][0]["yeu_cau"] = ["YC-99"]
    k["tai_lieu"][1]["loai"] = "uy_quyen"
    loi = " | ".join(_lap(goi, kh)["loi"])
    assert "180" in loi and "không dẫn block_id" in loi and "YC-99" in loi and "uy_quyen" in loi
    assert not (d / "ra").exists()


def test_tai_lieu_dan_khong_co_trong_goi(goi, kh):
    kh[0]["tai_lieu"][3]["file"][0]["ten_nop"] = "ten khac.pdf"
    assert any("'spec.pdf'" in x for x in _lap(goi, kh)["chua_duoc_nop"])


def test_goi_nop_kiem_file(tmp_path):
    (tmp_path / "gia.pdf").write_bytes(b"PK\x03\x04 khong phai pdf")
    (tmp_path / "hong.pdf").write_bytes(b"%PDF-1.4 hong /ByteRange [0 1]")
    muc = [{"ma": "1", "thu_muc": "A", "nguon": tmp_path / "gia.pdf"},
           {"ma": "2", "thu_muc": "A", "nguon": tmp_path / "hong.pdf"},
           {"ma": "3", "thu_muc": "A", "nguon": tmp_path / "gia.pdf", "ten_nop": "HONG.pdf"},
           {"ma": "4", "thu_muc": "A", "nguon": tmp_path / "khong-co.pdf"},
           {"ma": "5", "thu_muc": "../ngoai", "nguon": tmp_path / "gia.pdf"}]
    r = goi_nop.lap(muc, tmp_path / "goi")
    loi = " | ".join(r["loi"])
    for x in ("không phải file .pdf", "không mở được", "trùng tên", "không thấy file", "ra ngoài"):
        assert x in loi
    assert r["file"][1]["da_ky_so"] is True and not (tmp_path / "ngoai").exists()


def test_goi_nop_khong_xoa_file_nguoi_dung(tmp_path):
    (tmp_path / "a.png").write_bytes(b"\x89PNG....")
    muc = [{"ma": "1", "thu_muc": "A", "nguon": tmp_path / "a.png"}]
    goi = tmp_path / "goi"
    assert goi_nop.lap(muc, goi)["loi"] == [] and goi_nop.lap(muc, goi)["loi"] == []
    (goi / "A" / "da-ky.pdf").write_bytes(b"%PDF")
    (goi / "A" / "a.png").write_bytes(b"\x89PNG doi")
    k = goi_nop.kiem(goi)
    assert k["file_la"] == ["A/da-ky.pdf"] and k["doi"] == ["A/a.png"]
    assert "sửa tay" in goi_nop.lap(muc, goi)["loi"][0] and (goi / "A" / "da-ky.pdf").exists()
    khac = tmp_path / "khac"
    khac.mkdir()
    (khac / "x.txt").write_text("x")
    assert goi_nop.lap(muc, khac)["loi"] and (khac / "x.txt").exists()


def test_thong_tin_giay_to_kiem_cau_trich(goi, kh):
    k, d = kh
    boc_tach.boc([d / "spec.pdf"], d / "boc")
    k["boc_tach"] = "boc"
    cau = {"truong": "Thời gian chạy", "gia_tri": "120", "trang": 1, "quote": "Operating time 120 minutes"}
    f = k["tai_lieu"][3]["file"][0]
    f["trich"] = [cau, {**cau, "gia_tri": "150", "quote": "Operating time 150 minutes"}]
    r = _lap(goi, kh)
    assert [x["Kiểm câu trích"] for x in _bang(r["tong_hop"], "Thong_tin_giay_to")] == [
        boc_tach.KET_QUA[boc_tach.KHOP], boc_tach.KET_QUA[boc_tach.LECH]]
    f["trich"] = [{**cau, "gia_tri": "130"}]
    assert "130" in str(_lap(goi, kh)["loi"])
    f["trich"], k["tai_lieu"][3]["loai"] = [cau], "nhan_su"
    assert "nhân sự" in str(_lap(goi, kh)["loi"])
