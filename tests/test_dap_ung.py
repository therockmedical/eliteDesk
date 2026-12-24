import copy

import pytest
from openpyxl import Workbook, load_workbook
from reportlab.pdfgen import canvas

from bid_core import cau_hinh_chao as chc
from bid_core import dap_ung as du
from bid_core import doan_catalogue as dc
from bid_core.cau_hinh import khoa
from bid_core.db import connect
from bid_core.so_sanh import so_sanh

HDR = ["Mã model", "Cấp", "Vai trò", "Tên hàng hóa", "Hãng", "Model", "Xuất xứ", "SL", "ĐVT", "Mã hàng",
       "Bằng chứng", "Ghi chú", "Xác nhận"]
CHU = ["X100 Patient Monitor by H Corp. Main unit X100, cable CB-3 and cable CB-5 are supplied on order.",
       "Operating time: 120 minutes. Resolution 3,488 x 4,256. Printer module WS-9 is optional.",
       "Weight 5 lbs. Touch panel operation is available. Manufacturer certified to ISO13485:2016."]
F = "spec.pdf"


def _ts(tham_so, toan_tu, gia_tri, don_vi=None):
    return {"tham_so": tham_so, "toan_tu": toan_tu, "gia_tri": gia_tri, "don_vi": don_vi, "dieu_kien_do": None}


def _yc(i, nhom, quote, *ts, phan="P1", chunk="05_chuong_v_tskt"):
    return {"id": f"YC-{i}", "block_id": f"CV:{i}", "chunk": chunk, "phan_lo": phan, "nhom": nhom, "noi_dung": quote,
            "quote": quote, "nguon": "Chương V", "thong_so": list(ts), "needs_review": False}


KQ = {"ma_tbmt": "IB1", "yeu_cau": [
    _yc(1, "cau_hinh", "Máy chính: 01 bộ", _ts("Máy chính (số lượng)", ">=", "01", "bộ")),
    _yc(2, "cau_hinh", "Cáp đo: 02 cái", _ts("Cáp đo (số lượng)", ">=", "02", "cái")),
    _yc(3, "cau_hinh", "Gel: 01 lọ", _ts("Gel (số lượng)", ">=", "01", "lọ")),
    _yc(4, "ky_thuat", "Pin ≥ 90 phút", _ts("Thời gian pin", ">=", "90", "phút")),
    _yc(5, "ky_thuat", "Độ phân giải ≥ 2.500 x 3.000", _ts("Độ phân giải", ">=", "2.500 x 3.000", "điểm ảnh")),
    _yc(6, "ky_thuat", "Màn hình cảm ứng", _ts("Màn hình", "co", "cảm ứng")),
    _yc(7, "ky_thuat", "Có HL7", _ts("Giao thức", "co", "HL7")),
    _yc(8, "dich_vu_bao_hanh", "- Bảo hành 12 tháng", _ts("Bảo hành", ">=", "12", "tháng")),
    _yc(9, "yeu_cau_chung", "Giao hàng cả gói", phan=None, chunk="04_chuong_v_yeu_cau_chung"),
    _yc(10, "ky_thuat", "của phần khác", phan="P2"),
]}


@pytest.fixture
def conn(tmp_path):
    goc = tmp_path / "kho" / "monitor"
    goc.mkdir(parents=True)
    c = canvas.Canvas(str(goc / F))
    for i, s in enumerate(CHU):
        c.drawString(40, 780 - 40 * i, s)
    c.showPage()
    c.save()
    wb = Workbook()
    ws = wb.active
    ws.title = "CauHinh_ChuanHang"
    ws.append(HDR)
    for cap, vai_tro, ten, model in [(0, "máy chính", "Máy theo dõi", "X100"),
                                     (1, "phụ kiện tiêu chuẩn", "Cáp loại 3", "CB-3"),
                                     (1, "phụ kiện tiêu chuẩn", "Cáp loại 5", "CB-5"),
                                     (1, "phụ kiện tùy chọn", "Mô-đun in", "WS-9 / WS-8")]:
        ws.append(["X100", cap, vai_tro, ten, "H", model, "", None, "", "", f"{F} tr.1 (hãng)", "", ""])
    wb.save(tmp_path / "x100.xlsx")
    db = connect(":memory:")
    khoa(db, "-", tmp_path / "x100.xlsx", "Người duyệt", "chuan_hang")
    dc.nap(db, tmp_path / "kho")
    return db


@pytest.fixture
def dx(conn):
    p = chc.chuan_bi(conn, KQ, "P1", "X100")
    ma = {c["ten"]: c["id"] for c in p["cau_hinh_chuan"]}
    cau = lambda q: [{"file": F, "trang": 1, "quote": q}]
    return {"ma_phan": "P1", "ma_model": "X100", "dau_van_tay": p["dau_van_tay"],
            "chon": [{"id": ma["Máy theo dõi"], "yeu_cau": ["YC-1"]}, {"id": ma["Cáp loại 3"], "yeu_cau": ["YC-2"]}],
            "bo": [{"id": ma["Cáp loại 5"], "ly_do": "chỉ dùng loại 3"}],
            "mua_ngoai": [{"ten": "Gel", "yeu_cau": ["YC-3"]}],
            "thong_so": [{"yeu_cau": "YC-4", "gia_tri": "120", "don_vi": "phút", "bang_chung": cau("Operating time: 120 minutes")},
                         {"yeu_cau": "YC-5", "gia_tri": "3.488 x 4.256", "don_vi": "điểm ảnh",
                          "bang_chung": cau("Resolution 3,488 x 4,256")},
                         {"yeu_cau": "YC-6", "gia_tri": "cảm ứng", "bang_chung": cau("Touch panel operation is available")}]}


def _lap(conn, dx, **ts):
    if ts:
        dx = copy.deepcopy(dx)
        x = next((t for t in dx["thong_so"] if t["yeu_cau"] == ts["yeu_cau"]), None)
        if x is None:
            dx["thong_so"].append(ts)
        else:
            x.update(ts)
    r = du.lap(conn, KQ, dx)
    assert not r["loi"]
    return {d["id"]: d for d in r["dap_ung"]}, r


def test_dong_nao_cung_co_trang_thai(conn, dx):
    d, r = _lap(conn, dx)
    assert set(d) == {f"YC-{i}" for i in range(1, 10)}  # không lẫn yêu cầu của phần khác
    assert all(x["trang_thai"] in du.BANG_CHUNG and x["ket_qua"] in du.KET_QUA and x["viec"] in du.VIEC
               for x in d.values())
    assert [d[f"YC-{i}"]["ket_qua"] for i in (1, 2, 4, 5)] == [du.DAP_UNG] * 4
    assert d["YC-6"]["ket_qua"] == du.CHO  # chỉ khớp qua bản dịch
    assert (d["YC-7"]["ket_qua"], d["YC-7"]["trang_thai"]) == (du.LAM_RO, dc.CHUA_CO)  # chưa ai tìm
    assert d["YC-8"]["trang_thai"] == du.CAM_KET
    cap = next(x for x in r["cau_hinh"] if x["model"] == "CB-3")
    assert (cap["so_luong"], cap["don_vi"]) == (2, "cái")  # số lượng theo HSMT


def test_mua_ngoai_khong_phai_khong_dat(conn, dx):
    d, _ = _lap(conn, dx)
    assert (d["YC-3"]["ket_qua"], d["YC-3"]["viec"], d["YC-3"]["trang_thai"]) == (du.CHO, "mua_ngoai", dc.CHUA_CO)
    dx["mua_ngoai"][0]["phu_thuoc_may"] = True
    assert "phải ghi ly_do" in du.lap(conn, KQ, dx)["loi"][0]
    dx["mua_ngoai"][0]["ly_do"] = "chỉ hãng khác có"
    d, _ = _lap(conn, dx)
    assert d["YC-3"]["viec"] == "phu_thuoc_may" and "LƯU Ý" in d["YC-3"]["ly_do"]


@pytest.mark.parametrize(("ts", "ket_qua", "trang_thai"), [
    ({"bang_chung": [{"file": F, "trang": 1, "quote": "Operating time: 300 minutes on battery"}], "gia_tri": "300"},
     du.LAM_RO, dc.CHUA_CO),  # câu bịa
    ({"gia_tri": "125"}, du.LAM_RO, dc.CO),  # số không có trong câu trích
    ({"don_vi": "giờ"}, du.CHO, dc.CO),  # đơn vị không có trong câu trích
    ({"ncc": "Báo giá A"}, du.LAM_RO, dc.CHUA_DU),
    ({"can_xem": True}, du.CHO, dc.CO),
])
def test_khong_tu_ket_luan_dap_ung(conn, dx, ts, ket_qua, trang_thai):
    d, _ = _lap(conn, dx, yeu_cau="YC-4", **ts)
    assert (d["YC-4"]["ket_qua"], d["YC-4"]["trang_thai"]) == (ket_qua, trang_thai)


def test_khong_dat_khi_co_bang_chung(conn, dx):
    kq = copy.deepcopy(KQ)
    kq["yeu_cau"][3]["thong_so"][0]["gia_tri"] = "180"
    assert "đã khác" in du.lap(conn, kq, dx)["loi"][0]  # HSMT trích lại thì đề xuất cũ không dùng được
    dx["dau_van_tay"] = chc.dau_van_tay(chc.yeu_cau_cua_phan(kq, "P1"))
    d = {x["id"]: x for x in du.lap(conn, kq, dx)["dap_ung"]}
    assert (d["YC-4"]["ket_qua"], d["YC-4"]["viec"]) == (du.KHONG_DAP_UNG, "khong_dat")


def test_de_xuat_sai_thi_bao_loi(conn, dx):
    sot = {**dx, "bo": []}
    assert "chưa được chọn hay bỏ" in du.lap(conn, KQ, sot)["loi"][0]
    assert "không có yêu cầu YC-99" in du.lap(conn, KQ, {**dx, "cam_ket": ["YC-99"]})["loi"]
    assert "chỉ yêu cầu chung" in du.lap(conn, KQ, {**dx, "cam_ket": ["YC-4"]})["loi"][0]
    in_ = next(c["id"] for c in chc.cau_hinh_chuan(conn, "X100") if c["ten"] == "Mô-đun in")
    chon = lambda ma: {**dx, "chon": [*dx["chon"], {"id": in_, "yeu_cau": [], "ma": [ma]}]}
    assert "không có mã WS-7" in du.lap(conn, KQ, chon("WS-7"))["loi"][0]
    assert any(x["model"] == "WS-9" for x in du.lap(conn, KQ, chon("WS-9"))["cau_hinh"])


def test_so_dinh_chu_va_cac_cach_doc():
    assert du._so_la("ISO 13485:2016", "ISO13485:2016 Quality") == []
    assert du._so_la("3.488 x 4.256", "3,488 x 4,256") == []
    assert du._so_la("0,32", "0.32 – 320 mAs") == []
    assert du._so_la("SpO2 98", "SpO2 97%") == ["98"]


def test_xuat_khoa_duoc_va_so_voi_ban_khoa(conn, dx, tmp_path):
    _, r = _lap(conn, dx)
    assert r["khac_ban_khoa"] == {"phien_ban": None}
    f = du.xuat(r, tmp_path / "ra")
    wb = load_workbook(f["xlsx"])
    assert wb.sheetnames == ["Can_xem", "Dap_ung", "CauHinh_Chao", "Khac_chuan_hang"]
    assert wb["Dap_ung"].max_row == 10
    assert "Mã" in str(wb["Dap_ung"]["B1"].value)
    k = khoa(conn, "IB1", f["xlsx"], "Người duyệt", "chao")
    assert k["P1"]["phien_ban"] == 1 and k["P1"]["so_dong"] == 3
    _, r = _lap(conn, dx)
    assert (r["khac_ban_khoa"]["them"], r["khac_ban_khoa"]["bot"]) == ([], [])


def test_dien_mau_ghi_ro_cho_chua_xong(conn, dx):
    _, r = _lap(conn, dx)
    m = du.dien_mau(r)
    assert m["CV:4"] == ("120 phút", f"{F} tr.1")
    assert m["CV:7"] == ("(chưa có) [Tìm bằng chứng của hãng]", "chưa có bằng chứng")


def test_nguon_dien_nam_trong_dai():
    yc = {"tham_so": "Nguồn điện", "toan_tu": "=", "gia_tri": "220", "don_vi": "V"}
    assert so_sanh(yc, {"gia_tri": "100 đến 240", "don_vi": "V"})["ket_qua"] == "dat"
    assert so_sanh(yc, {"gia_tri": "100 đến 127", "don_vi": "V"})["ket_qua"] == "khong_dat"
    assert so_sanh({**yc, "tham_so": "Điện áp ra"}, {"gia_tri": "100 đến 240", "don_vi": "V"})["ket_qua"] == "can_lam_ro"
