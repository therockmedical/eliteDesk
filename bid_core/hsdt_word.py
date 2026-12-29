"""Các file E-HSDT bản nháp sinh bằng code: mẫu riêng của HSMT chép nguyên văn, và thuyết minh kỹ thuật ghép từ bảng đáp ứng.

Thuyết minh chỉ lấy giá trị đã có câu trích; thông số chưa đủ bằng chứng được liệt kê riêng, không viết thành lời khẳng định.
"""

from __future__ import annotations

import re
from pathlib import Path

from bid_core import dap_ung as du
from bid_core import doan_catalogue as dcat
from bid_core.extract.goi import GoiDaParse
from bid_core.extract.quote import norm


def _khoang(t: dict, goi: GoiDaParse) -> list:
    tu, den = goi.khoi[t["mau"]["tu"]], goi.khoi[t["mau"]["den"]]
    return goi.theo_tai_lieu[tu.tai_lieu][goi.vi_tri[tu.block_id]:goi.vi_tri[den.block_id] + 1]


def _mau_xlsx(t: dict, goi: GoiDaParse, nha_thau: dict, dich: Path) -> None:
    """Chép đoạn và bảng của mẫu sang Excel; tiêu đề cột trùng khóa trong `nha_thau` thì điền vào dòng trống đầu tiên."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    ws = wb.active
    ws.title = t["ma"]
    dong, bang_cu, hang_dien = 1, None, 0
    tieu_de: dict[int, str] = {}
    for k in _khoang(t, goi):
        if k.bang is None:
            if bang_cu is not None:
                dong, bang_cu = ws.max_row + 2, None
            ws.cell(row=dong, column=1, value=k.van_ban)
            dong += 1
            continue
        if bang_cu != k.bang:
            bang_cu, goc = k.bang, dong
        c = ws.cell(row=goc + k.hang - 1, column=k.cot)
        c.value = f"{c.value} {k.van_ban}" if c.value else k.van_ban
        c.alignment = Alignment(wrap_text=True, vertical="top")
        if k.hang == 1:
            c.font, tieu_de[k.cot] = Font(bold=True), str(c.value)
            ws.column_dimensions[get_column_letter(k.cot)].width = 20
        elif not re.fullmatch(r"\(?\d+\)?", k.van_ban.strip()):  # dòng ví dụ của mẫu ("...", "vn0105...")
            c.value = None
            continue
        hang_dien = c.row + 1
    for cot, ten in tieu_de.items():
        if v := nha_thau.get(ten):
            ws.cell(row=hang_dien, column=cot, value=v)
    wb.save(dich)


def _mau_docx(t: dict, goi: GoiDaParse, goi_dir: Path, dich: Path) -> None:
    """Giữ nguyên định dạng gốc: mở file Word của HSMT rồi bỏ mọi thứ nằm ngoài mẫu."""
    from docx import Document

    ds = _khoang(t, goi)
    nguon = next(goi_dir.rglob(ds[0].file))
    doc = Document(str(nguon))
    body = doc.element.body
    lien = lambda s: re.sub(r"\s", "", norm(s))  # khối gộp nhiều đoạn của một ô bằng dấu cách, XML thì không
    chu = lambda e: lien("".join(x.text or "" for x in e.iter() if x.tag.endswith("}t")))
    phan_tu = [e for e in body if not e.tag.endswith("}sectPr")]
    dau = next(i for i, e in enumerate(phan_tu) if chu(e) == lien(ds[0].van_ban))
    cuoi = next(i for i, e in enumerate(phan_tu) if i >= dau and lien(ds[-1].van_ban) in chu(e))
    for i, e in enumerate(phan_tu):
        if not dau <= i <= cuoi:
            body.remove(e)
    doc.save(str(dich))


def _bang(doc, tieu_de: tuple, hang: list) -> None:
    b = doc.add_table(rows=1, cols=len(tieu_de))
    b.style = "Table Grid"
    for o, t in zip(b.rows[0].cells, tieu_de, strict=True):
        o.paragraphs[0].add_run(t).bold = True
    for h in hang:
        for o, t in zip(b.add_row().cells, h, strict=True):
            o.text = str(t)


def _nguon(d: dict) -> str:
    return "; ".join(dict.fromkeys(re.sub(r': ".*', "", b, flags=re.DOTALL) for b in d["bang_chung"]))


def thuyet_minh(t: dict, kh: dict, goi: GoiDaParse, chao: dict, dich: Path) -> None:
    """Thuyết minh kỹ thuật của một phần: cấu hình, thông số có bằng chứng, cam kết theo HSMT, biện pháp, phần còn thiếu."""
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Pt, RGBColor

    p, c = t["phan"], chao[t["phan"]]
    doc = Document()
    doc.styles["Normal"].font.name, doc.styles["Normal"].font.size = "Times New Roman", Pt(13)
    for s in ("Title", "Heading 1"):  # kiểu tiêu đề mặc định dùng phông theo theme, phải bỏ mới nhận Times New Roman
        doc.styles[s].font.name, doc.styles[s].font.color.rgb = "Times New Roman", RGBColor(0, 0, 0)
        doc.styles[s].font.size = Pt(16 if s == "Title" else 14)
        for k in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            doc.styles[s].element.rPr.rFonts.attrib.pop(qn(f"w:{k}"), None)
    doc.add_paragraph().add_run("BẢN DỰ THẢO: người có thẩm quyền của nhà thầu duyệt trước khi ký").bold = True
    doc.add_heading("THUYẾT MINH KỸ THUẬT VÀ BIỆN PHÁP CUNG CẤP, LẮP ĐẶT", 0)
    ten = next((x["name"] for x in goi.phan_lo if x["code"] == p), "")
    doc.add_paragraph(f"E-TBMT: {goi.ma_tbmt}. {ten} ({p}).")
    doc.add_paragraph("Nhà thầu: [cần điền]")
    doc.add_heading("1. Hàng hóa chào và cấu hình", 1)
    _bang(doc, ("STT", "Hàng hóa", "Ký mã hiệu", "Hãng", "Xuất xứ", "Số lượng cho một máy"),
          [(i, d["ten"], d["model"] or "[cần điền]", d["hang"] or "[cần điền]", d["xuat_xu"] or "[cần điền]",
            f"{d['so_luong']:g} {d['don_vi']}") for i, d in enumerate(c["cau_hinh"], 1)])
    if x := kh["phan"][p].get("mau_10b", {}).get("can_xem"):
        doc.add_paragraph(f"Cần xem: {x}")
    du_bc = [d for d in c["dap_ung"] if d["trang_thai"] in (dcat.CO, dcat.DOI_CHIEU) and d["nhom"] != "cau_hinh"
             and d["ket_qua"] in (du.DAP_UNG, du.CHO)]
    doc.add_heading("2. Thông số kỹ thuật đã có tài liệu của hãng", 1)
    doc.add_paragraph("Dòng ghi dấu (*) có câu của hãng nhưng còn chờ người duyệt xác nhận cách hiểu.")
    _bang(doc, ("Yêu cầu của E-HSMT", "Thông số chào", "Tài liệu tham chiếu"),
          [(d["nguyen_van"], d["gia_tri_chao"] + ("" if d["ket_qua"] == du.DAP_UNG else " (*)"), _nguon(d)) for d in du_bc])
    doc.add_heading("3. Cam kết về hàng hóa và dịch vụ", 1)
    for d in c["dap_ung"]:
        if d["trang_thai"] == du.CAM_KET:
            doc.add_paragraph(d["gia_tri_chao"].removeprefix("Cam kết: "), style="List Bullet")
    for i, m in enumerate((m for m in kh.get("bien_phap", []) if m.get("phan") in (None, p)), 4):
        doc.add_heading(f"{i}. {m['tieu_de']}", 1)
        for x in m["doan"]:
            doc.add_paragraph(x)
    thieu = [d for d in c["dap_ung"] if d not in du_bc and d["viec"] not in ("xong", "cam_ket") and d["nhom"] != "cau_hinh"]
    if thieu:
        doc.add_heading("PHỤ LỤC NỘI BỘ (bỏ trước khi nộp): thông số chưa đủ bằng chứng", 1)
        _bang(doc, ("Yêu cầu của E-HSMT", "Việc còn lại", "Lý do"),
              [(d["nguyen_van"], du.VIEC[d["viec"]], d["ly_do"]) for d in thieu])
    doc.save(str(dich))


def tao_mau(t: dict, kh: dict, goi: GoiDaParse, chao: dict, goi_dir: Path, ra: Path) -> list[Path]:
    """`t["mau"]` = {tu, den, dang: xlsx|docx} (mẫu trong file Word của HSMT) hoặc {dang: thuyet_minh}."""
    ra.mkdir(parents=True, exist_ok=True)
    dang = t["mau"]["dang"]
    dich = ra / (t["mau"]["ten"] + (".xlsx" if dang == "xlsx" else ".docx"))
    if dang == "thuyet_minh":
        thuyet_minh(t, kh, goi, chao, dich)
    elif dang == "xlsx":
        _mau_xlsx(t, goi, kh.get("nha_thau") or {}, dich)
    else:
        _mau_docx(t, goi, goi_dir, dich)
    return [dich]
