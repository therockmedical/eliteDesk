from bid_core.phu_thuoc import doc_luat, kiem

NHOM = [{"ten": "Máy thở", "trang_thai": "nhap", "nhan_dien": ["máy thở"], "luat": [
    {"id": "A", "noi_dung": "dây thở", "khi": [], "can": [["dây thở"]], "tru": ["phổi giả"], "muc": "chan",
     "can_cu": "de_xuat"},
    {"id": "B", "noi_dung": "CO2", "model": "V600", "khi": ["cảm biến CO2"], "can": [["cuvette"], ["CO2-1", "CO2-2"]],
     "muc": "chan", "can_cu": "hang", "file": "x.pdf", "trang": 3, "quote": "q"}]}]


def _dong(*phu, chinh="máy thở | v600 | "):
    return [(True, chinh)] + [(False, x) for x in phu]


def test_kiem():
    r = kiem(_dong("phổi giả cho dây thở | | ", "cảm biến co2 | | ", "cáp | co2-10 | "), NHOM)
    assert [x["id"] for x in r["thieu"]] == ["A", "B"]  # phổi giả không phải dây thở; CO2-10 không phải CO2-1
    assert r["thieu"][1]["can_mot_trong"] == [["cuvette"], ["CO2-1", "CO2-2"]]
    assert r["thieu"][1]["can_cu"] == "x.pdf tr.3" and r["thieu"][0]["can_cu"] == "đề xuất"
    r = kiem(_dong("dây thở người lớn | | ", "cảm biến co2 | | ", "cuvette | co2-2 | "), NHOM)
    assert r["da_ap"] == 2 and not r["thieu"]


def test_chi_ap_dung_nhom_va_model():
    assert kiem(_dong("dây thở | | ", "cảm biến co2 | | ", chinh="máy thở | v300 | "), NHOM)["da_ap"] == 1
    assert kiem(_dong(chinh="máy siêu âm | | "), NHOM) == {"nhom": [], "da_ap": 0, "thieu": []}


def test_mon_mua_ngoai_va_mon_chi_hang_co():
    nhom = [{**NHOM[0], "luat": [{**NHOM[0]["luat"][0], "muc": "bo_sung"}, {**NHOM[0]["luat"][1], "chi_hang": True}]}]
    a, b = kiem(_dong("cảm biến co2 | | "), nhom)["thieu"]
    assert a["muc"] == "bo_sung" and "mua bổ sung" in a["luu_y"]
    assert b["muc"] == "chan" and "cài theo hãng" in b["luu_y"]
    assert "luu_y" not in kiem(_dong(), NHOM)["thieu"][0]


def test_file_luat_hop_le():
    nhom = doc_luat()
    luat = [lu for g in nhom for lu in g["luat"]]
    assert len({lu["id"] for lu in luat}) == len(luat)
    for g in nhom:
        assert g["trang_thai"] in ("nhap", "da_duyet") and g["nhan_dien"]
    for lu in luat:
        assert lu["muc"] in ("chan", "can_xem", "bo_sung") and lu["can"] and all(lu["can"])
        assert not (lu["muc"] == "bo_sung" and lu.get("chi_hang"))
        if lu["can_cu"] == "hang":
            assert lu["file"] and lu["trang"] and lu["quote"]
        else:
            assert lu["can_cu"] == "de_xuat" and "file" not in lu
