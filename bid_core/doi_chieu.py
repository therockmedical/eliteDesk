"""Nhật ký đối chiếu theo tiêu chí (hạng mục 1.11, spec 16.3 + 16.5).

Mỗi kết luận về một tiêu chí là một bản ghi chỉ-ghi-thêm trong bảng `nhat_ky` (bang='doi_chieu',
dong_id='<IB>:<tiêu chí>'): yêu cầu gốc, bằng chứng (file + sha256 + loại nguồn), căn cứ, kết quả do code
tính, giải thích, người ghi. Bản sửa là bản ghi mới; bản ghi mới nhất của một tiêu chí là kết luận hiện hành.

`kiem_lai` tính lại sha256 của từng file bằng chứng: file đổi hoặc mất thì ghi thêm bản ghi
`can_kiem_lai` (kết luận cũ không còn dùng được cho đến khi ghi lại). Code không tự kết luận lại.
"""

from __future__ import annotations

import json
from pathlib import Path

from bid_core.parser.document import sha256_file

BANG = "doi_chieu"
LOAI_NGUON = ("phap_ly", "hang", "ncc_tu_soan")  # thứ tự ưu tiên (CLAUDE.md quy tắc 9)
_MO_TA = {"mat_file": "mất file", "doi_noi_dung": "đổi nội dung", "ngoai_thu_muc_goc": "nằm ngoài thư mục gốc"}
GHI, CAN_KIEM_LAI = "ghi", "can_kiem_lai"


def _trang_thai_bang_chung(bc: list[dict]) -> str:
    if not bc:
        return "chua_co_bang_chung"
    if all(b["loai_nguon"] == "ncc_tu_soan" for b in bc):
        return "chua_du"  # chỉ có báo giá / bảng tự soạn
    return "co"


def _duong_dan(goc: Path, file: str) -> Path | None:
    """File bằng chứng trong `goc`; None nếu đường dẫn (tuyệt đối, `..`, link) trỏ ra ngoài."""
    p = (goc / file).resolve()
    return p if p.is_relative_to(goc.resolve()) else None


def ghi(conn, ma_tbmt: str, tieu_chi: str, ket_qua: str, bang_chung: list[dict] | None = None, *,
        yeu_cau: dict | None = None, can_cu: list | None = None, giai_thich: str | None = None,
        nguoi: str = "code", goc: str | Path = ".", ly_do: str | None = None) -> dict:
    """Ghi một kết luận. `bang_chung` = [{file, loai_nguon, trang?, url?, ngay_tai?}], `file` tương đối với `goc`.

    sha256 do code tính lúc ghi; file không tồn tại thì báo lỗi (không ghi kết luận trên bằng chứng không có)."""
    goc = Path(goc)
    bc = []
    for b in bang_chung or []:
        if b.get("loai_nguon") not in LOAI_NGUON:
            raise ValueError(f"loai_nguon phải thuộc {LOAI_NGUON}: {b}")
        if b.get("url") and not b.get("ngay_tai"):
            raise ValueError(f"Bằng chứng tải từ mạng phải có ngay_tai kèm url: {b['file']}")
        p = _duong_dan(goc, b["file"])
        if p is None:
            raise ValueError(f"File bằng chứng nằm ngoài thư mục gốc {goc}: {b['file']}")
        if not p.is_file():
            raise FileNotFoundError(f"Không thấy file bằng chứng: {p}")
        bc.append({**b, "sha256": sha256_file(p)})
    ban_ghi = {"ket_qua": ket_qua, "trang_thai": GHI, "trang_thai_bang_chung": _trang_thai_bang_chung(bc),
               "bang_chung": bc, "yeu_cau": yeu_cau, "can_cu": can_cu or [], "giai_thich": giai_thich}
    dong_id = f"{ma_tbmt}:{tieu_chi}"
    cu = _cuoi(conn, dong_id)
    with conn:
        conn.execute("INSERT INTO nhat_ky (bang, dong_id, hanh_dong, gia_tri_cu, gia_tri_moi, ly_do, nguoi) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (BANG, dong_id, GHI, cu["gia_tri_moi"] if cu else None,
                      json.dumps(ban_ghi, ensure_ascii=False), ly_do, nguoi))
    return {"tieu_chi": tieu_chi, **ban_ghi}


def _cuoi(conn, dong_id: str):
    r = conn.execute("SELECT id, hanh_dong, gia_tri_moi, luc, nguoi FROM nhat_ky WHERE bang=? AND dong_id=? "
                     "ORDER BY id DESC LIMIT 1", (BANG, dong_id)).fetchone()
    return dict(zip(("id", "hanh_dong", "gia_tri_moi", "luc", "nguoi"), r)) if r else None


def hien_hanh(conn, ma_tbmt: str) -> list[dict]:
    """Kết luận hiện hành (bản ghi mới nhất) của từng tiêu chí trong gói."""
    rows = conn.execute(
        "SELECT dong_id, gia_tri_moi, luc, nguoi FROM nhat_ky n WHERE bang=?1 AND substr(dong_id, 1, length(?2)) = ?2 AND id = "
        "(SELECT MAX(id) FROM nhat_ky WHERE bang=n.bang AND dong_id=n.dong_id) ORDER BY dong_id",
        (BANG, f"{ma_tbmt}:")).fetchall()
    return [{"tieu_chi": d.split(":", 1)[1], **json.loads(g), "luc": luc, "nguoi": ng} for d, g, luc, ng in rows]


def kiem_lai(conn, ma_tbmt: str, goc: str | Path = ".", nguoi: str = "code") -> dict:
    """Tính lại sha256 bằng chứng của mọi kết luận hiện hành; file đổi/mất → ghi thêm bản ghi `can_kiem_lai`."""
    goc = Path(goc)
    moi, van_cho = [], []
    for kl in hien_hanh(conn, ma_tbmt):
        if kl["trang_thai"] == CAN_KIEM_LAI:
            van_cho.append({"tieu_chi": kl["tieu_chi"], "thay_doi": kl.get("thay_doi", [])})
            continue
        thay_doi = []
        for b in kl["bang_chung"]:
            p = _duong_dan(goc, b["file"])
            if p is None:
                thay_doi.append({"file": b["file"], "loai": "ngoai_thu_muc_goc"})
            elif not p.is_file():
                thay_doi.append({"file": b["file"], "loai": "mat_file"})
            elif sha256_file(p) != b["sha256"]:
                thay_doi.append({"file": b["file"], "loai": "doi_noi_dung"})
        if not thay_doi:
            continue
        dong_id = f"{ma_tbmt}:{kl['tieu_chi']}"
        cu = _cuoi(conn, dong_id)
        ban_ghi = {**json.loads(cu["gia_tri_moi"]), "trang_thai": CAN_KIEM_LAI, "thay_doi": thay_doi}
        ly_do = "; ".join(f"{t['file']}: {_MO_TA[t['loai']]}" for t in thay_doi)
        with conn:
            conn.execute("INSERT INTO nhat_ky (bang, dong_id, hanh_dong, gia_tri_cu, gia_tri_moi, ly_do, nguoi) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?)",
                         (BANG, dong_id, CAN_KIEM_LAI, cu["gia_tri_moi"],
                          json.dumps(ban_ghi, ensure_ascii=False), ly_do, nguoi))
        moi.append({"tieu_chi": kl["tieu_chi"], "thay_doi": thay_doi})
    return {"ma_tbmt": ma_tbmt, "can_kiem_lai_moi": moi, "dang_cho_kiem_lai": van_cho}
