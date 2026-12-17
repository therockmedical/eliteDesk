import json

from bid_core.extract.goi import load_goi
from bid_core.sua_doi import chay, so_sanh


def _goi(d, khoi, yeu_cau=None):
    p = d / "_parsed"
    p.mkdir(parents=True)
    (p / "package.json").write_text(json.dumps({"meta": {"ma_tbmt": "IB1"}}), encoding="utf-8")
    (p / "chunks.json").write_text(json.dumps({"05": [b for b, _ in khoi]}), encoding="utf-8")
    with open(p / "blocks.jsonl", "w", encoding="utf-8") as f:
        f.writelines(json.dumps({"tai_lieu": b.split(":")[0], "file": "x.docx", "block_id": b, "van_ban": t},
                               ensure_ascii=False) + "\n" for b, t in khoi)
    if yeu_cau is not None:
        (p / "extract").mkdir()
        (p / "extract" / "ket_qua.json").write_text(json.dumps({"yeu_cau": yeu_cau}, ensure_ascii=False),
                                                    encoding="utf-8")
    return d


CU = [("CV:1", "Thủy tinh thể mềm"), ("CV:2", "Kèm theo Cartridge và injector dạng xoay"),
      ("CV:3", "- Đạt tiêu chuẩn FDA, CE"), ("CV:4", "Bảo hành 12 tháng")]


def test_doi_noi_dung_va_bo_qua_khoang_trang(tmp_path):
    moi = [("CV:1", "Thủy tinh thể mềm"), ("CV:2", "Kèm theo Cartridge và injector"),
           ("CV:3", "-Đạt tiêu chuẩn FDA, CE"), ("CV:4", "Bảo hành 12 tháng")]
    ss = so_sanh(load_goi(_goi(tmp_path / "cu", CU)), load_goi(_goi(tmp_path / "moi", moi)))
    assert [d["block_id_cu"] for d in ss["doi"]] == ["CV:2"]  # CV:3 chỉ khác khoảng trắng
    assert not ss["them"] and not ss["bot"] and ss["so_khoi_lech_so"] == 0


def test_chen_dong_lam_lech_so_van_ghep_dung(tmp_path):
    moi = [("CV:1", "Thủy tinh thể mềm"), ("CV:2", "Dòng mới chèn"), ("CV:3", CU[1][1]),
           ("CV:4", CU[2][1]), ("CV:5", "Bảo hành 24 tháng")]
    ss = so_sanh(load_goi(_goi(tmp_path / "cu", CU)), load_goi(_goi(tmp_path / "moi", moi)))
    assert [d["block_id_moi"] for d in ss["them"]] == ["CV:2"]
    assert ss["anh_xa"]["CV:2"] == "CV:3" and ss["anh_xa"]["CV:3"] == "CV:4"
    assert [(d["block_id_cu"], d["block_id_moi"]) for d in ss["doi"]] == [("CV:4", "CV:5")]


def test_danh_dau_yeu_cau_cham_khoi_doi(tmp_path):
    yc = [{"id": "YC-0001", "block_id": "CV:1", "noi_dung": "Tên hàng", "quote": "Thủy tinh thể mềm"},
          {"id": "YC-0002", "block_id": "CV:2", "noi_dung": "Injector xoay", "quote": "injector dạng xoay",
           "thong_so": [{"block_id": "CV:3", "quote": "FDA, CE"}]},
          {"id": "YC-0003", "block_id": "CV:4", "noi_dung": "Bảo hành", "quote": "Bảo hành 12 tháng"}]
    moi = [("CV:1", "Thủy tinh thể mềm"), ("CV:2", "Kèm theo Cartridge và injector"),
           ("CV:3", "- Đạt tiêu chuẩn FDA/CE"), ("CV:4", "Bảo hành 12 tháng")]
    cu = _goi(tmp_path / "cu", CU, yc)
    m = _goi(tmp_path / "moi", moi)
    r = chay(m, cu)
    assert r["thong_ke"]["doi"] == 2 and r["thong_ke"]["yeu_cau_can_xem_lai"] == 1
    out = json.loads((m / "_parsed" / "sua_doi.json").read_text(encoding="utf-8"))
    y = out["yeu_cau_anh_huong"][0]
    assert y["id"] == "YC-0002" and {t["block_id"] for t in y["thay_doi"]} == {"CV:2", "CV:3"}
    assert "FDA/CE" in (m / "_parsed" / "sua_doi.md").read_text(encoding="utf-8")


def test_bid_status_cli(monkeypatch, capsys):
    from bid_core.cli import main

    monkeypatch.delenv("BID_HOME", raising=False)
    rc = main(["status"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 1 and out["bid_home_dat"] is False and any("BID_HOME" in c for c in out["canh_bao"])
