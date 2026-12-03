"""Checklist nộp thầu 3 tầng (hạng mục 1.17)."""

from bid_core.extract.checklist import lap, muc1_hop_le, tang_cua
from tests.goi_gia import goi_gia

KHOI = [
    ("WF:40", "Chương III. TIÊU CHUẨN ĐÁNH GIÁ E-HSDT"),
    ("WF:41", "Mục 1. Đánh giá tính hợp lệ của E-HSDT"),
    ("WF:42", "E-HSDT của nhà thầu được đánh giá là hợp lệ khi đáp ứng đầy đủ các nội dung sau đây:"),
    ("WF:43", "1. Có bảo đảm dự thầu không vi phạm một trong các trường hợp quy định tại Mục 18.3 E-CDNT."),
    ("WF:44", "2. Không có tên trong hai hoặc nhiều E-HSDT với tư cách là nhà thầu chính;"),
    ("WF:45", "1 Trường hợp liên danh thì ghi chú chân trang."),
    ("WF:46", "đối với nhà thầu liên danh thì phải có thỏa thuận liên danh."),
    ("WF:47", "Nhà thầu có E-HSDT hợp lệ được xem xét, đánh giá về năng lực."),
    ("WF:48", "3. Khoản ngoài Mục 1"),
    ("CV:1", "Bảo hành 24 tháng"),
]


def test_muc1_hop_le():
    m = muc1_hop_le(goi_gia(KHOI))
    assert [x["block_id"] for x in m] == ["WF:43", "WF:44"]
    assert m[1]["noi_dung"].endswith("thỏa thuận liên danh.") and "chân trang" not in m[1]["noi_dung"]
    assert m[0]["quote"].startswith("1. Có bảo đảm dự thầu")


def test_tang_cua_luat_tat_dinh():
    assert tang_cua({"loai": "dieu_kien_loai_tru", "tang_checklist": "A_truoc_dong_thau"}) == "C_loai_thang"
    assert tang_cua({"loai": "khong_bat_buoc", "tang_checklist": "C_loai_thang"}) is None
    assert tang_cua({"loai": "bat_buoc", "nhom": "bao_dam_du_thau"}) == "C_loai_thang"
    assert tang_cua({"loai": "bat_buoc", "tang_checklist": "B_doi_chieu_ky_hd"}) == "B_doi_chieu_ky_hd"
    assert tang_cua({"loai": "bat_buoc"}) is None


def test_lap_thu_tu_va_khong_trung():
    yc = [{"id": "YC1", "noi_dung": "Bảo hành", "block_id": "CV:1", "quote": "Bảo hành 24 tháng", "loai": "bat_buoc",
           "tang_checklist": "A_truoc_dong_thau", "needs_review": False},
          {"id": "YC2", "noi_dung": "BĐDT", "block_id": "WF:43", "quote": "1. Có bảo đảm dự thầu", "loai": "bat_buoc",
           "nhom": "bao_dam_du_thau", "needs_review": True}]
    rows = lap(goi_gia(KHOI), {"yeu_cau": yc})
    assert [(r["tang"], r["block_id"], r["nguon_dong"]) for r in rows] == [
        ("A_truoc_dong_thau", "CV:1", "LLM"),
        ("C_loai_thang", "WF:43", "Luật tất định"),  # YC2, không lặp dòng Mục 1 cùng block
        ("C_loai_thang", "WF:44", "Luật tất định"),
    ]
    assert rows[1]["id"] == "YC2"
