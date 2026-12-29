"""Các file E-HSDT bản nháp sinh bằng code: mẫu riêng của HSMT chép nguyên văn, và thuyết minh kỹ thuật ghép từ bảng đáp ứng.

Thuyết minh chỉ lấy giá trị đã có câu trích. Thông số chưa đủ bằng chứng và ghi chú nội bộ chỉ nằm ở file Excel tổng hợp,
không đưa vào file sẽ nộp.
"""

from __future__ import annotations

import re
from copy import deepcopy
from pathlib import Path

from docx.oxml.ns import qn

from bid_core import dap_ung as du
from bid_core import doan_catalogue as dcat
from bid_core.extract.chuan_hoa import tra_don_vi
from bid_core.extract.goi import GoiDaParse
from bid_core.extract.quote import norm
from bid_core.soat_word import CHO_DUYET, DU_THAO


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
    # khổ giấy, hướng giấy của mẫu nằm ở ngắt section đầu tiên từ cuối mẫu trở đi, không phải ở section cuối file
    khac = next((x for e in phan_tu[cuoi:] for x in e.iter(qn("w:sectPr"))), None)
    if khac is not None:
        body.replace(body.sectPr, deepcopy(khac))
        khac.getparent().remove(khac)
    for i, e in enumerate(phan_tu):
        if not dau <= i <= cuoi:
            body.remove(e)
    for s in doc.sections:
        _kho_a4(s)
    _xoa_tac_gia(doc)
    doc.save(str(dich))


def _kho_a4(s) -> None:
    from docx.shared import Cm

    s.page_width, s.page_height = (Cm(29.7), Cm(21)) if s.page_width > s.page_height else (Cm(21), Cm(29.7))


def _xoa_tac_gia(doc) -> None:
    """Bỏ tên người soạn HSMT (mẫu chép từ file của chủ đầu tư) hoặc tên thư viện khỏi thuộc tính file."""
    doc.core_properties.author = doc.core_properties.last_modified_by = doc.core_properties.comments = ""


def _dat(tag: str, **thuoc_tinh):
    from docx.oxml import OxmlElement

    e = OxmlElement(tag)
    for k, v in thuoc_tinh.items():
        e.set(qn(f"w:{k}"), v)
    return e


def _viet(p, chu: str, **dinh_dang) -> None:
    """Thêm chữ vào đoạn, tô vàng chỗ còn phải điền hoặc còn chờ duyệt để người dùng không bỏ sót."""
    from docx.enum.text import WD_COLOR_INDEX

    for x in re.split(r"(\[[^\[\]]+\]|\(\*\))", chu):
        if x:
            r = p.add_run(x)
            for k, v in dinh_dang.items():
                setattr(r.font, k, v)
            if x[0] == "[" or x == CHO_DUYET:
                r.font.highlight_color = WD_COLOR_INDEX.YELLOW


def _bang(doc, cot: tuple, hang: list) -> None:
    """`cot` = ((tiêu đề, bề rộng cm, canh giữa?), ...), tổng 16 cm. Tiêu đề lặp ở mỗi trang, một hàng không bị cắt đôi."""
    from docx.enum.text import WD_ALIGN_PARAGRAPH as CANH
    from docx.shared import Cm, Pt

    b = doc.add_table(rows=1 + len(hang), cols=len(cot))
    b.style, b.autofit = "Table Grid", False
    for g, (_, rong, _) in zip(b.columns, cot, strict=True):
        g.width = Cm(rong)
    for i, (r, h) in enumerate(zip(b.rows, [[c[0] for c in cot], *hang], strict=True)):
        r._tr.get_or_add_trPr().append(_dat("w:cantSplit"))
        if i == 0:
            r._tr.trPr.append(_dat("w:tblHeader"))
        for o, t, (_, rong, giua) in zip(r.cells, h, cot, strict=True):
            o.width = Cm(rong)
            p = o.paragraphs[0]
            p.alignment = CANH.CENTER if giua or i == 0 else CANH.LEFT
            p.paragraph_format.first_line_indent, p.paragraph_format.line_spacing = Cm(0), 1.0
            p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(2)
            _viet(p, str(t), size=Pt(11), bold=i == 0)


def _hoa_dau(s: str) -> str:
    """Bỏ gạch đầu dòng của HSMT, viết hoa chữ đầu; không đụng ký hiệu ("kV, mAs") và ô chỉ có đơn vị ("mm")."""
    s = re.sub(r"^['’]?[-+•*]\s*", "", s.strip())
    tu = re.match(r"\w*", s)[0]
    return s[:1].upper() + s[1:] if tu.isalpha() and tu.islower() and not tra_don_vi(s) else s


def _cam_ket(ds: list[str]) -> list[str]:
    """Các dòng cam kết sau câu dẫn "Nhà thầu cam kết": bỏ chữ cam kết lặp, bỏ dòng trùng (giữ dòng đầy đủ hơn)."""
    ra: list[str] = []
    for x in ds:
        x = re.sub(r"^(nhà thầu )?(có )?cam kết (về )?", "", x.removeprefix("Cam kết: ").strip(" -+"), flags=re.IGNORECASE)
        x = _hoa_dau(x).rstrip(" .;") + "."
        khoa = norm(x).rstrip(".")
        trung = [i for i, y in enumerate(ra) if norm(y).startswith(khoa) or khoa.startswith(norm(y).rstrip("."))]
        if not trung:
            ra.append(x)
        elif len(x) > len(ra[trung[0]]):
            ra[trung[0]] = x
    return ra


def _nguon(d: dict, tai_lieu: dict[str, str]) -> str:
    """"file.pdf tr.4 (hãng)" → "TL1 tr.4 (hãng)"; tên file ghi một lần ở danh sách dưới bảng."""
    ra = []
    for b in d["bang_chung"]:
        b = re.sub(r': ".*', "", b, flags=re.DOTALL)
        if m := re.match(r"(.+?\.\w{3,4})(?= tr\.|$)", b):
            b = tai_lieu.setdefault(m[1], f"TL{len(tai_lieu) + 1}") + b[m.end():]
        ra.append(b)
    return "; ".join(dict.fromkeys(ra))


def _trang_trong(doc) -> None:
    """Khổ A4, lề trái 3 cm, Times New Roman 13, số trang ở chân trang, dòng bản dự thảo ở đầu trang."""
    from docx.enum.text import WD_ALIGN_PARAGRAPH as CANH
    from docx.shared import Cm, Pt, RGBColor

    s = doc.sections[0]
    _kho_a4(s)
    s.left_margin, s.right_margin, s.top_margin, s.bottom_margin = Cm(3), Cm(2), Cm(2), Cm(2)
    for ten, co in (("Normal", 13), ("Title", 15), ("Heading 1", 13), ("List Bullet", 13)):
        k = doc.styles[ten]
        k.font.name, k.font.size, k.font.color.rgb = "Times New Roman", Pt(co), RGBColor(0, 0, 0)
        fonts = k.element.rPr.rFonts  # kiểu mặc định dùng phông theo theme, phải bỏ mới nhận Times New Roman
        for x in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
            fonts.attrib.pop(qn(f"w:{x}"), None)
        for x in ("eastAsia", "cs"):
            fonts.set(qn(f"w:{x}"), "Times New Roman")
        k.paragraph_format.space_before, k.paragraph_format.space_after = Pt(0), Pt(6)
        k.paragraph_format.line_spacing = 1.15
    doc.styles["Normal"].paragraph_format.alignment = CANH.JUSTIFY
    title = doc.styles["Title"]
    title.font.bold, title.paragraph_format.alignment = True, CANH.CENTER
    if (vien := title.element.pPr.find(qn("w:pBdr"))) is not None:
        title.element.pPr.remove(vien)
    doc.styles["Heading 1"].paragraph_format.space_before = Pt(12)
    dau, chan = s.header.paragraphs[0], s.footer.paragraphs[0]
    dau.alignment = chan.alignment = CANH.CENTER
    _viet(dau, f"{DU_THAO}: người có thẩm quyền của nhà thầu duyệt trước khi ký", bold=True, size=Pt(10))
    for loai, chu in (("begin", ""), (None, "PAGE"), ("end", "")):
        r = chan.add_run()
        if loai:
            r._r.append(_dat("w:fldChar", fldCharType=loai))
        else:
            r._r.append(_dat("w:instrText"))
            r._r[-1].text = chu


def thuyet_minh(t: dict, kh: dict, goi: GoiDaParse, chao: dict, dich: Path) -> None:
    """Thuyết minh kỹ thuật của một phần: cấu hình, thông số có bằng chứng, cam kết theo HSMT, biện pháp, chỗ ký."""
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH as CANH
    from docx.shared import Cm

    p, c = t["phan"], chao[t["phan"]]
    doc = Document()
    _trang_trong(doc)
    _xoa_tac_gia(doc)

    def doan(chu: str) -> None:
        x = doc.add_paragraph()
        x.paragraph_format.first_line_indent = Cm(1)
        _viet(x, chu)

    doc.add_heading("THUYẾT MINH KỸ THUẬT\nVÀ BIỆN PHÁP CUNG CẤP, LẮP ĐẶT", 0)
    ten = next((x["name"] for x in goi.phan_lo if x["code"] == p), "")
    doan(f"E-TBMT: {goi.ma_tbmt}. {ten} ({p}).")
    doan("Nhà thầu: [cần điền]")
    doc.add_heading("1. Hàng hóa chào và cấu hình", 1)
    _bang(doc, (("STT", 1.4, True), ("Hàng hóa", 4.9, False), ("Ký mã hiệu", 3.4, False), ("Hãng", 2.3, False),
                ("Xuất xứ", 2.0, False), ("Số lượng cho một máy", 2.0, True)),
          [(i, d["ten"], d["model"] or "[cần điền]", d["hang"] or "[cần điền]", d["xuat_xu"] or "[cần điền]",
            f"{d['so_luong']:g} {(d['don_vi'] or '').lower()}".strip()) for i, d in enumerate(c["cau_hinh"], 1)])
    du_bc = [d for d in c["dap_ung"] if d["trang_thai"] in (dcat.CO, dcat.DOI_CHIEU) and d["nhom"] != "cau_hinh"
             and d["ket_qua"] in (du.DAP_UNG, du.CHO)]
    doc.add_heading("2. Thông số kỹ thuật đã có tài liệu của hãng", 1)
    if any(d["ket_qua"] == du.CHO for d in du_bc):
        doan(f"Dòng ghi dấu {CHO_DUYET} có câu của hãng nhưng còn chờ người duyệt xác nhận cách hiểu.")
    tai_lieu: dict[str, str] = {}
    _bang(doc, (("Yêu cầu của E-HSMT", 6.5, False), ("Thông số chào", 5.5, False), ("Tài liệu tham chiếu", 4.0, False)),
          [(_hoa_dau(d["nguyen_van"]), _hoa_dau(d["gia_tri_chao"]) + ("" if d["ket_qua"] == du.DAP_UNG else f" {CHO_DUYET}"),
            _nguon(d, tai_lieu)) for d in du_bc])
    if tai_lieu:
        x = doc.add_paragraph()
        x.paragraph_format.space_before, x.paragraph_format.keep_with_next = Cm(0.2), True
        _viet(x, "Tài liệu tham chiếu kèm theo E-HSDT:")
        for f, ma in tai_lieu.items():
            y = doc.add_paragraph(f"{ma}: {f}")
            y.alignment = CANH.LEFT
    doc.add_heading("3. Cam kết về hàng hóa và dịch vụ", 1)
    doan("Nhà thầu cam kết thực hiện các nội dung sau theo yêu cầu của E-HSMT:")
    for x in _cam_ket([d["gia_tri_chao"] for d in c["dap_ung"] if d["trang_thai"] == du.CAM_KET]):
        doc.add_paragraph(x, style="List Bullet")
    for i, m in enumerate((m for m in kh.get("bien_phap", []) if m.get("phan") in (None, p)), 4):
        doc.add_heading(f"{i}. {m['tieu_de']}", 1)
        for x in m["doan"]:
            doan(x)
    for i, x in enumerate(("[địa danh, ngày tháng năm]", "ĐẠI DIỆN HỢP PHÁP CỦA NHÀ THẦU", "[ký, ghi rõ họ tên và đóng dấu]")):
        y = doc.add_paragraph()
        y.alignment, y.paragraph_format.left_indent = CANH.CENTER, Cm(7)
        y.paragraph_format.space_before, y.paragraph_format.keep_with_next = Cm(0.6 if i == 0 else 0), i < 2
        _viet(y, x, bold=i == 1, italic=i != 1)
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
