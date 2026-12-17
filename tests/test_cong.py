"""1.13: bảng cổng đo gộp kết quả mới nhất của từng HSMT."""

import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("cong", Path(__file__).resolve().parents[1] / "eval" / "cong.py")
cong = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cong)


def _ghi(d, ten, **k):
    rec = {"ma_tbmt": "IB1", "ngay": "2026-12-01", "recall_yeu_cau_llm": 1.0, "recall_yeu_cau_sau_hang_doi": 1.0,
           "recall_loai_tru_va_cot_loi_llm": 1.0, "thong_so": {"ty_le_sai": 0.0, "sai": 0, "bat_duoc": 40}, "ty_le_quote_khop": 1.0,
           "quote_khong_khop_ma_khong_needs_review": 0, "co": {"thua": 0}, **k}
    (d / ten).write_text(json.dumps(rec), encoding="utf-8")


def test_moi_nhat_va_nguong(tmp_path):
    _ghi(tmp_path, "IB1__2026-12-01__a.json", recall_yeu_cau_llm=0.5)
    _ghi(tmp_path, "IB1__2026-12-02__b.json", ngay="2026-12-02", recall_yeu_cau_llm=0.96)
    _ghi(tmp_path, "IB2__2026-12-02__b.json", ma_tbmt="IB2", ngay="2026-12-02", thong_so={"ty_le_sai": 0.04, "sai": 4, "bat_duoc": 100})
    r = cong.bang(cong.moi_nhat(tmp_path))
    d = {x["chi_so"]: x for x in r["chi_so"]}
    assert r["so_hsmt"] == 2 and d["Recall yêu cầu bắt buộc, riêng LLM"]["kem_nhat"] == 0.96
    ts = d["Dòng thông số trích sai"]
    assert ts["kem_nhat"] == round(4 / 140, 4) and ts["dat_1a"] is True and ts["dat_1b"] is True  # tổng: 4/140
    assert not r["dat_cong_1b"] and r["con_thieu"][0] == "8 HSMT có golden"


def test_cung_ngay_lay_theo_thoi_diem_khong_theo_ten_file(tmp_path):
    """Hai lần chấm cùng ngày: '8fca098' đứng sau '6f66415' theo chữ cái nhưng là bản cũ."""
    _ghi(tmp_path, "IB1__2026-12-01__8fca098.json", recall_yeu_cau_llm=0.88, thoi_diem="2026-12-01T09:00:00+07:00")
    _ghi(tmp_path, "IB1__2026-12-01__6f66415.json", recall_yeu_cau_llm=0.97, thoi_diem="2026-12-01T15:00:00+07:00")
    assert cong.moi_nhat(tmp_path)["IB1"]["recall_yeu_cau_llm"] == 0.97


def test_co_sai_can_tren_va_chua_do(tmp_path):
    _ghi(tmp_path, "IB1.json", co={"thua": 3})
    d = {x["chi_so"]: x for x in cong.bang(cong.moi_nhat(tmp_path))["chi_so"]}
    assert d["Cờ pháp lý sai trên mỗi HSMT (cận trên)"]["dat_1b"] is False
    _ghi(tmp_path, "IB2.json", ma_tbmt="IB2", co={})  # kết quả cũ chưa đo cờ thừa
    r = cong.bang(cong.moi_nhat(tmp_path))
    assert "đo Cờ pháp lý sai trên mỗi HSMT (cận trên)" in r["con_thieu"]


def test_thong_so_sai_tinh_theo_tong(tmp_path):
    """Chốt 17/12/2026: gói nhỏ sai 1/24 (4,2%) nhưng tổng 3/532 thì đạt."""
    _ghi(tmp_path, "IB1.json", thong_so={"ty_le_sai": 0.0417, "sai": 1, "bat_duoc": 24})
    _ghi(tmp_path, "IB2.json", ma_tbmt="IB2", thong_so={"ty_le_sai": 0.0039, "sai": 2, "bat_duoc": 508})
    d = {x["chi_so"]: x for x in cong.bang(cong.moi_nhat(tmp_path))["chi_so"]}
    assert d["Dòng thông số trích sai"]["kem_nhat"] == round(3 / 532, 4)
    assert d["Dòng thông số trích sai"]["dat_1b"] is True
