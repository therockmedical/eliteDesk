"""Luật phụ thuộc thành phần (hạng mục 2.3): cấu hình có món này thì phải có món kia.

Luật ở `rules/phu_kien_bat_buoc.yaml`. So khớp theo từ khóa trên tên, model và mã hàng của từng dòng (không phân biệt
hoa thường, đúng ranh giới từ). Chỉ báo thiếu và gợi ý, không tự thêm dòng vào cấu hình; người duyệt chốt.
Kết quả là lưu ý về cấu hình, không phải kết luận đạt/không đạt theo HSMT.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

LUU_Y_BO_SUNG = "mua ngoài được, không cần có trong catalogue: thêm vào danh sách mua bổ sung"
LUU_Y_CHI_HANG = "chỉ hãng máy có: HSMT đòi đích danh món này thì xem có bị cài theo hãng không"
LUAT = Path(__file__).resolve().parent.parent / "rules" / "phu_kien_bat_buoc.yaml"


def doc_luat(path: str | Path = LUAT) -> list[dict]:
    import yaml

    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))["nhom"]


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s).casefold()


def _co(tu_khoa: list[str], van_ban: str) -> bool:
    """Từ khóa kết thúc bằng `*` khớp mọi hậu tố của mã: 'EZU-RVF1*' nhận 'EZU-RVF1A'."""
    return any(re.search(r"(?<!\w)" + re.escape(_nfc(t.rstrip("*"))) + (r"[\w-]*" if t.endswith("*") else "")
                         + r"(?!\w)", van_ban) for t in tu_khoa)


def cau_hinh(conn, ma_tbmt: str | None, ma_phan: str) -> list[tuple[bool, str]]:
    """Dòng cấu hình đã khóa ở phiên bản mới nhất: [(là máy chính, 'tên | model | mã hàng')]."""
    gd = "chao" if ma_tbmt else "chuan_hang"
    return [(cha is None, _nfc(f"{ten} | {model or ''} | {nguon or ''}")) for cha, ten, model, nguon in conn.execute(
        "SELECT parent_id, ten_goc, model, nguon FROM dong_cau_hinh WHERE ma_tbmt IS ? AND ma_phan=? AND giai_doan=?"
        " AND phien_ban=(SELECT MAX(phien_ban) FROM dong_cau_hinh WHERE ma_tbmt IS ? AND ma_phan=? AND giai_doan=?)"
        " ORDER BY id", (ma_tbmt, ma_phan, gd) * 2)]


def kiem(dong: list[tuple[bool, str]], nhom: list[dict]) -> dict:
    """Áp luật lên một cấu hình. Trả {nhom, trang_thai, da_ap, thieu}; máy không thuộc nhóm nào → nhom rỗng."""
    kq = {"nhom": [], "da_ap": 0, "thieu": []}
    chinh = " ; ".join(vb for la_chinh, vb in dong if la_chinh)
    phu = [vb for la_chinh, vb in dong if not la_chinh]
    for g in nhom:
        if not _co(g["nhan_dien"], chinh):
            continue
        kq["nhom"].append({"ten": g["ten"], "trang_thai": g["trang_thai"]})
        for lu in g["luat"]:
            if lu.get("model") and not _co([lu["model"]], chinh):
                continue
            if lu["khi"] and not any(_co(lu["khi"], vb) for vb in phu):
                continue
            kq["da_ap"] += 1
            tinh = [vb for vb in phu if not _co(lu.get("tru") or [], vb)]
            thieu = [c for c in lu["can"] if not any(_co(c, vb) for vb in tinh)]
            if thieu:
                kq["thieu"].append({"id": lu["id"], "muc": lu["muc"], "noi_dung": lu["noi_dung"], "can_mot_trong": thieu,
                                    "can_cu": f"{lu['file']} tr.{lu['trang']}" if lu["can_cu"] == "hang" else "đề xuất"})
                if luu_y := LUU_Y_BO_SUNG if lu["muc"] == "bo_sung" else LUU_Y_CHI_HANG if lu.get("chi_hang") else None:
                    kq["thieu"][-1]["luu_y"] = luu_y
    return kq
