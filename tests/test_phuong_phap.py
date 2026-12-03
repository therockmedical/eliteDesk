"""Nhận diện phương pháp đánh giá (1.5): câu mẫu lấy từ E-HSMT thật (công khai), ghép thành gói giả."""

from bid_core.extract.phuong_phap import nhan_dien
from tests.goi_gia import goi_gia

EBDL = [
    ("WF:1.6", ("1.1. Chủ đầu tư quy định tại E-BDL phát hành bộ E-HSMT này để lựa chọn nhà thầu thực hiện gói thầu "
               "mua sắm hàng hóa theo phương thức một giai đoạn một túi hồ sơ.")),
    ("WF:41.10", "Phương pháp đánh giá E-HSDT là:"),
    ("WF:41.11", "- Đánh giá về năng lực và kinh nghiệm: Đạt/Không đạt."),
    ("WF:41.12", "- Đánh giá về kỹ thuật: Đạt/Không đạt."),
    ("WF:41.13", "- Đánh giá về tài chính: Phương pháp giá thấp nhất."),
    # câu chỉ dẫn của mẫu: không được hiểu là "chấm điểm"
    ("WF:73.1", ("Mục 3. Tiêu chuẩn đánh giá về kỹ thuật Sử dụng tiêu chí đạt/không đạt hoặc phương pháp chấm điểm "
                "để xây dựng tiêu chuẩn đánh giá về kỹ thuật.")),
    ("WF:73.15", ("Phương pháp đánh giá: Đạt/Không đạt Căn cứ quy mô, tính chất của gói thầu mà xác định mức độ yêu "
                 "cầu đối với từng nội dung.")),
    ("WF:74.1", ("các tiêu chí chi tiết không cơ bản trong tiêu chí tổng quát ngoài tiêu chí đạt, không đạt, được áp "
                "dụng thêm tiêu chí chấp nhận được nhưng không được vượt quá 30% tổng số các tiêu chí chi tiết.")),
    ("WF:75.1", "Mục 4. Tiêu chuẩn đánh giá về tài chính Chọn phương pháp đánh giá về giá: Phương pháp giá thấp nhất"),
    # câu của Mục 2 (năng lực) không phải kỹ thuật
    ("WF:45.2", "Sử dụng tiêu chí đạt, không đạt để xây dựng tiêu chuẩn đánh giá về năng lực và kinh nghiệm"),
    ("CV:13", "- Hình thức lựa chọn nhà thầu: Đấu thầu rộng rãi; trong nước không sơ tuyển; qua mạng, chia phần."),
    ("CV:14", "- Phương thức lựa chọn nhà thầu: Một giai đoạn, một túi hồ sơ."),
]


def test_dat_khong_dat_gia_thap_nhat():
    r = nhan_dien(goi_gia(EBDL))
    assert r["ky_thuat"]["gia_tri"] == "dat_khong_dat"
    assert r["tai_chinh"]["gia_tri"] == "gia_thap_nhat"
    assert r["nang_luc"]["gia_tri"] == "dat_khong_dat"
    assert r["phuong_thuc"]["gia_tri"] == "mot_giai_doan_mot_tui"
    assert r["pham_vi_mvp"] == "trong_pham_vi" and not r["needs_review"]
    assert r["chap_nhan_duoc"] == {"ap_dung": True, "nguong_phan_tram": 30, "bang_chung": r["chap_nhan_duoc"]["bang_chung"]}
    assert r["hinh_thuc"]["gia_tri"].startswith("Đấu thầu rộng rãi")
    bc = {b["block_id"] for b in r["ky_thuat"]["bang_chung"]}
    assert "WF:41.12" in bc and "WF:73.1" not in bc and "WF:45.2" not in bc
    # bằng chứng là nguyên văn khối
    assert all(b["quote"] == dict(EBDL)[b["block_id"]] for b in r["ky_thuat"]["bang_chung"])


def test_gia_danh_gia():
    khoi = [(b, t.replace("giá thấp nhất", "giá đánh giá")) for b, t in EBDL]
    assert nhan_dien(goi_gia(khoi))["tai_chinh"]["gia_tri"] == "gia_danh_gia"


def test_cham_diem_ngoai_pham_vi():
    khoi = [(b, t) for b, t in EBDL if b not in ("WF:41.12", "WF:73.15")]
    khoi.append(("WF:41.12", "- Đánh giá về kỹ thuật: Chấm điểm."))
    khoi.append(("WF:73.15", "Phương pháp đánh giá: chấm điểm theo thang điểm 100"))
    r = nhan_dien(goi_gia(khoi))
    assert r["ky_thuat"]["gia_tri"] == "cham_diem"
    assert r["pham_vi_mvp"] == "ngoai_pham_vi" and r["needs_review"]


def test_hai_nguon_lech_nhau_can_xem():
    khoi = [(b, t) for b, t in EBDL if b != "WF:73.15"] + [("WF:73.15", "Phương pháp đánh giá: chấm điểm")]
    r = nhan_dien(goi_gia(khoi))
    assert r["ky_thuat"]["xung_dot"] == ["cham_diem", "dat_khong_dat"]
    assert r["needs_review"] and any("khác nhau" in x for x in r["ly_do_xem_lai"])


def test_khong_thay_thi_khong_ro():
    r = nhan_dien(goi_gia([("WF:1.1", "Chương I. Chỉ dẫn nhà thầu")]))
    assert r["ky_thuat"]["gia_tri"] is None and r["pham_vi_mvp"] == "khong_ro" and r["needs_review"]


def test_hai_tui_ngoai_pham_vi():
    khoi = [(b, t) for b, t in EBDL if b not in ("WF:1.6", "CV:14")]
    khoi.append(("CV:14", "- Phương thức lựa chọn nhà thầu: Một giai đoạn hai túi hồ sơ."))
    r = nhan_dien(goi_gia(khoi))
    assert r["phuong_thuc"]["gia_tri"] == "mot_giai_doan_hai_tui" and r["pham_vi_mvp"] == "ngoai_pham_vi"
