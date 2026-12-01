import json
import sqlite3
from pathlib import Path

import pytest

from bid_core.db import connect

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def db():
    conn = connect()
    conn.execute("INSERT INTO goi_thau(ma_tbmt) VALUES ('IB2600622367')")
    conn.execute(
        "INSERT INTO tai_lieu(id, ma_tbmt, ten_file, sha256, loai) VALUES ('t', 'IB2600622367', 'f', 'x', 'dinh_kem')"
    )
    conn.execute("INSERT INTO khoi(block_id, tai_lieu_id, loai, van_ban) VALUES ('CV:1', 't', 'doan', 'v')")
    return conn


def test_quote_khong_khop_bat_buoc_needs_review(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO yeu_cau(id, ma_tbmt, block_id, quote, noi_dung, trang_thai_quote, needs_review)"
            " VALUES ('y', 'IB2600622367', 'CV:1', 'q', 'n', 'khong_khop', 0)"
        )


def test_needs_review_mac_dinh(db):
    db.execute(
        "INSERT INTO yeu_cau(id, ma_tbmt, block_id, quote, noi_dung) VALUES ('y', 'IB2600622367', 'CV:1', 'q', 'n')"
    )
    assert db.execute("SELECT needs_review FROM yeu_cau").fetchone()[0] == 1


def test_khong_ap_dung_phai_co_ly_do(db):
    db.execute(
        "INSERT INTO yeu_cau(id, ma_tbmt, block_id, quote, noi_dung) VALUES ('y', 'IB2600622367', 'CV:1', 'q', 'n')"
    )
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO dong_dap_ung(id, yeu_cau_id, ket_qua) VALUES ('d', 'y', 'khong_ap_dung')")


def test_nhat_ky_chi_ghi_them(db):
    db.execute("INSERT INTO nhat_ky(bang, dong_id, hanh_dong) VALUES ('yeu_cau', 'y', 'sua')")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE nhat_ky SET ly_do = 'x'")
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM nhat_ky")


def test_json_schema_hop_le():
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads((ROOT / "references" / "hsmt_extract.schema.json").read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    ok = {
        "ma_tbmt": "IB2600622367",
        "khoi_da_doc": ["CV:52"],
        "yeu_cau": [
            {
                "block_id": "CV:52",
                "quote": "Công suất máy phát tia tối đa: ≥ 5 kW",
                "noi_dung": "Công suất máy phát tia tối đa ≥ 5 kW",
                "nhom": "ky_thuat",
                "loai": "ky_thuat_cot_loi",
                "thong_so": [
                    {"tham_so": "Công suất", "toan_tu": ">=", "gia_tri": "5", "don_vi": "kW", "quote": "≥ 5 kW"}
                ],
            }
        ],
    }
    jsonschema.validate(ok, schema)


def test_cau_hinh_da_khoa_khong_sua_duoc(db):
    db.execute(
        "INSERT INTO dong_cau_hinh(id, ma_tbmt, giai_doan, ten_goc, khoa_luc) "
        "VALUES ('c1', 'IB2600622367', 'chao', 'Máy X-quang', datetime('now'))"
    )
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("UPDATE dong_cau_hinh SET model = 'X' WHERE id = 'c1'")


def test_checklist_tang_hop_le(db):
    db.execute(
        "INSERT INTO checklist_nop_thau(id, ma_tbmt, tang, hang_muc) "
        "VALUES ('k1', 'IB2600622367', 'C_loai_thang', 'Mẫu 10B ghi rõ ký mã hiệu, hãng, xuất xứ')"
    )
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO checklist_nop_thau(id, ma_tbmt, tang, hang_muc) VALUES ('k2', 'IB2600622367', 'D', 'x')")
