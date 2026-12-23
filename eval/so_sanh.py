"""Chấm bộ so thông số (2.4) trên `eval/so-sanh/ca_kiem_thu.yaml`: python eval/so_sanh.py"""

import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bid_core.so_sanh import so_sanh

CA = Path(__file__).parent / "so-sanh" / "ca_kiem_thu.yaml"


def cham() -> tuple[str, list[tuple[dict, dict]]]:
    d = yaml.safe_load(CA.read_text(encoding="utf-8"))
    return d["trang_thai"], [(c, so_sanh(c, {"gia_tri": c["chao"], "don_vi": c.get("chao_don_vi"),
                                             "dieu_kien_do": c.get("chao_dieu_kien_do")})) for c in d["ca"]]


if __name__ == "__main__":
    trang_thai, kq = cham()
    sai = [(c, r) for c, r in kq if r["ket_qua"] != c["ket_qua"]]
    for c, r in sai:
        print(f"{c['id']} {c['tham_so']}: {c['toan_tu']} {c['gia_tri']} | chào {c['chao']!r} → {r['ket_qua']}"
              f" ({r['ly_do']}); đáp án {c['ket_qua']}")
    print(f"Đúng {len(kq) - len(sai)}/{len(kq)} ca; đáp án: {trang_thai}")
    sys.exit(bool(sai))
