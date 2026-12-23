import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "eval"))
from so_sanh import cham

from bid_core.extract.chuan_hoa import chuan_hoa
from bid_core.so_sanh import so_sanh


@pytest.mark.parametrize(("ca", "kq"), cham()[1], ids=lambda x: x.get("id", ""))
def test_bo_ca_kiem_thu(ca, kq):
    assert kq["ket_qua"] == ca["ket_qua"], kq["ly_do"]
    assert kq["ly_do"]
    assert ("canh_bao" in kq) == ca.get("canh_bao", False)


def test_gia_tri_rat_nho_khong_lam_tron_ve_0():
    assert chuan_hoa("<=", "0,1", "nm")["max"] == 1e-7
    assert chuan_hoa(">=", "1.257.142.857", None)["min"] == 1257142857


@pytest.mark.parametrize("gia_tri", ["", None, "  "])
def test_khong_co_gia_tri_chao(gia_tri):
    r = so_sanh({"tham_so": "x", "toan_tu": ">=", "gia_tri": "5", "don_vi": "kg"}, {"gia_tri": gia_tri})
    assert r == {"ket_qua": "can_lam_ro", "ly_do": "chưa có bằng chứng"}
