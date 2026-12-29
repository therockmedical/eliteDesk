"""Gói nộp E-HSDT đã kiểm (giai đoạn 3): chép file vào thư mục nộp, kiểm từng file, ghi mã băm.

Chỉ chuẩn bị thư mục trên máy: không upload, không ký số, không gọi cổng muasamcong hay phần mềm ký. Kiểm được: tên file,
phần mở rộng, nội dung có đúng loại file, mở được, số trang, có lớp chữ, có chữ ký số trong PDF (chỉ biết CÓ chữ ký, không
xác thực chữ ký). Giới hạn dung lượng của cổng không ghi trong HSMT nên chỉ kiểm khi người dùng đưa số vào.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from bid_core.parser.document import sha256_file
from bid_core.soat_word import soat

MANIFEST = "goi-nop.json"
_TEN_CAM = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def _mo_pdf(p: Path) -> dict:
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(p)
    try:
        co_chu = any(pdf[i].get_textpage().get_text_range().strip() for i in range(len(pdf)))
        return {"so_trang": len(pdf), "co_lop_chu": co_chu}
    finally:
        pdf.close()


def _mo_xlsx(p: Path) -> dict:
    from openpyxl import load_workbook

    wb = load_workbook(p, read_only=True)
    try:
        return {"so_trang": len(wb.sheetnames)}
    finally:
        wb.close()


def _mo_docx(p: Path) -> dict:
    from docx import Document

    Document(str(p))
    return {}


# đuôi → (các dãy byte đầu file, MIME, hàm mở thử)
LOAI = {
    ".pdf": ((b"%PDF",), "application/pdf", _mo_pdf),
    ".xlsx": ((b"PK\x03\x04",), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", _mo_xlsx),
    ".docx": ((b"PK\x03\x04",), "application/vnd.openxmlformats-officedocument.wordprocessingml.document", _mo_docx),
    ".jpg": ((b"\xff\xd8\xff",), "image/jpeg", None),
    ".jpeg": ((b"\xff\xd8\xff",), "image/jpeg", None),
    ".png": ((b"\x89PNG",), "image/png", None),
}


def kiem_file(p: str | Path, toi_da_mb: float | None = None) -> dict:
    """Thông tin và lỗi của một file. `loi` rỗng = qua mọi phép kiểm đã chạy."""
    p = Path(p)
    r: dict = {"ten": p.name, "kich_thuoc": p.stat().st_size, "sha256": sha256_file(p), "mime": None,
               "so_trang": None, "co_lop_chu": None, "da_ky_so": None, "loi": []}
    if _TEN_CAM.search(p.name) or p.stem != p.stem.strip(" ."):
        r["loi"].append("tên file có ký tự không dùng được trên Windows")
    if toi_da_mb and r["kich_thuoc"] > toi_da_mb * 1024 * 1024:
        r["loi"].append(f"file lớn hơn {toi_da_mb:g} MB")
    loai = LOAI.get(p.suffix.lower())
    if not loai:
        r["loi"].append(f"loại file {p.suffix or '(không đuôi)'} chưa hỗ trợ kiểm")
        return r
    dau, r["mime"], mo = loai
    raw = p.read_bytes()
    if not raw.startswith(dau):
        r["loi"].append(f"nội dung không phải file {p.suffix.lower()}")
        return r
    if mo:
        try:
            r.update(mo(p))
        except Exception as e:  # noqa: BLE001 - thư viện nào báo lỗi thì file cũng không dùng được
            r["loi"].append(f"không mở được: {type(e).__name__}")
    if p.suffix.lower() == ".pdf":
        r["da_ky_so"] = b"/ByteRange" in raw
    return r


def lap(muc: list[dict], ra: str | Path, toi_da_mb: float | None = None) -> dict:
    """`muc` = [{ma, thu_muc, nguon, ten_nop?, ban_nhap?}] → chép vào `ra`, kiểm, ghi manifest. `ra` phải trống hoặc là
    gói do hàm này lập lần trước (có manifest): gói cũ bị thay, thư mục khác không bao giờ bị xóa."""
    ra = Path(ra)
    if ra.exists() and any(ra.iterdir()):
        if not (ra / MANIFEST).is_file():
            return {"loi": [f"{ra} đã có file không do lệnh này tạo: chọn thư mục khác"], "file": []}
        k = kiem(ra)
        if la := k["file_la"] + k["doi"]:
            return {"loi": [f"{ra} có file thêm hoặc sửa tay ({', '.join(la[:3])}): chép ra chỗ khác, khai vào kế hoạch"],
                    "file": []}
        shutil.rmtree(ra)
    ra.mkdir(parents=True, exist_ok=True)
    out, loi, da_co = [], [], {}
    for m in muc:
        nguon = Path(m["nguon"])
        dich = ra / m["thu_muc"] / (m.get("ten_nop") or nguon.name)
        rel = dich.relative_to(ra).as_posix() if ".." not in dich.parts else ""
        if not rel:
            loi.append(f"{m['ma']}: đường dẫn nộp ra ngoài thư mục gói")
            continue
        if not nguon.is_file():
            loi.append(f"{m['ma']}: không thấy file {nguon}")
            continue
        if rel.lower() in da_co:
            loi.append(f"{m['ma']}: trùng tên nộp với {da_co[rel.lower()]}: {rel}")
            continue
        da_co[rel.lower()] = m["ma"]
        dich.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(nguon, dich)
        k = kiem_file(dich, toi_da_mb)
        loi += [f"{m['ma']}: {rel}: {x}" for x in k["loi"]]
        out.append({"ma": m["ma"], "duong_dan": rel, "ban_nhap": bool(m.get("ban_nhap")), **k})
    r = {"file": out, "loi": loi}
    (ra / MANIFEST).write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    return r


def _word_can_sua(p: Path) -> list[str]:
    try:
        return soat(p)
    except Exception as e:  # noqa: BLE001 - file người dùng thay vào có thể hỏng kiểu bất kỳ
        return [f"không mở được: {type(e).__name__}"]


def kiem(ra: str | Path) -> dict:
    """Kiểm lại gói ngay trước khi nộp: file đổi, file mất, file lạ so với manifest, file Word còn chỗ phải sửa."""
    ra = Path(ra)
    cu = {f["duong_dan"]: f for f in json.loads((ra / MANIFEST).read_text(encoding="utf-8"))["file"]}
    co = {p.relative_to(ra).as_posix(): p for p in ra.rglob("*") if p.is_file() and p.name != MANIFEST}
    return {"so_file": len(cu), "mat": sorted(set(cu) - set(co)), "file_la": sorted(set(co) - set(cu)),
            "doi": sorted(k for k in cu.keys() & co.keys() if sha256_file(co[k]) != cu[k]["sha256"]),
            "ban_nhap": sorted(k for k, f in cu.items() if f["ban_nhap"]),
            "word_can_sua": {k: x for k, p in sorted(co.items()) if p.suffix.lower() == ".docx" and (x := _word_can_sua(p))}}
