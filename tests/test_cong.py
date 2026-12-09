"""1.13: bảng cổng đo gộp kết quả mới nhất của từng HSMT."""

import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("cong", Path(__file__).resolve().parents[1] / "eval" / "cong.py")
cong = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cong)


def _ghi(d, ten, **k):
    rec = {"ma_tbmt": "IB1", "ngay": "2026-12-01", "recall_yeu_cau_llm": 1.0, "recall_yeu_cau_sau_hang_doi": 1.0,
           "recall_loai_tru_va_cot_loi_llm": 1.0, "thong_so": {"ty_le_sai": 0.0}, "ty_le_quote_khop": 1.0,
           "quote_khong_khop_ma_khong_needs_review": 0, **k}
    (d / ten).write_text(json.dumps(rec), encoding="utf-8")


def test_moi_nhat_va_nguong(tmp_path):
    _ghi(tmp_path, "IB1__2026-12-01__a.json", recall_yeu_cau_llm=0.5)
    _ghi(tmp_path, "IB1__2026-12-02__b.json", ngay="2026-12-02", recall_yeu_cau_llm=0.96)
    _ghi(tmp_path, "IB2__2026-12-02__b.json", ma_tbmt="IB2", ngay="2026-12-02", thong_so={"ty_le_sai": 0.04})
    r = cong.bang(cong.moi_nhat(tmp_path))
    d = {x["chi_so"]: x for x in r["chi_so"]}
    assert r["so_hsmt"] == 2 and d["Recall yêu cầu bắt buộc, riêng LLM"]["kem_nhat"] == 0.96
    ts = d["Dòng thông số trích sai"]
    assert ts["kem_nhat"] == 0.04 and ts["dat_1a"] is True and ts["dat_1b"] is False
    assert not r["dat_cong_1b"] and r["con_thieu"][0] == "8 HSMT có golden"
