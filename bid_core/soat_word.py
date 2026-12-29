"""Soát file Word của E-HSDT: chỗ còn phải điền, dấu vết bản nháp, khổ giấy, phông chữ. Chỉ báo, không tự sửa file."""

from __future__ import annotations

import re
from pathlib import Path

DU_THAO = "BẢN DỰ THẢO"
CHO_DUYET = "(*)"
A4 = (21.0, 29.7)  # cm
_O_VUONG = re.compile(r"\[[^\[\]]{2,}\]")  # [cần điền], [Ký, ghi rõ họ tên và đóng dấu]
_CHO_TRONG = re.compile(r"(?:…{2,}|(?<=\s)…|\.{4,}|_{2,})[…._\s]*")  # "……", " … ", "....", "___" là chỗ điền của mẫu
_PHONG_KY_HIEU = {"Symbol", "Wingdings", "Courier New"}  # phông của dấu đầu dòng


def _khoi_chu(doc) -> list:
    """Phần thân cùng mọi đầu trang, chân trang (gốc XML): gồm cả chữ trong bảng lồng và khung chữ."""
    ra = [doc.element.body]
    for s in doc.sections:
        ra += [x._element for x in (s.header, s.footer, s.first_page_header, s.first_page_footer)
               if not x.is_linked_to_previous]
    return ra


def soat(f: str | Path) -> list[str]:
    from docx import Document
    from docx.oxml.ns import qn

    doc = Document(str(f))
    goc = _khoi_chu(doc)
    doan = ["".join(t.text or "" for t in p.iter(qn("w:t"))) for g in goc for p in g.iter(qn("w:p"))]
    loi = []
    if any(DU_THAO in x for x in doan):
        loi.append(f"còn dòng '{DU_THAO}'")
    if n := sum(x.count(CHO_DUYET) for x in doan):
        loi.append(f"còn {n} dấu {CHO_DUYET} chờ duyệt")
    if n := sum(len(_O_VUONG.findall(x)) + len(_CHO_TRONG.findall(x)) for x in doan):
        loi.append(f"còn {n} chỗ trống phải điền hoặc ký")
    if any(next(g.iter(qn("w:ins"), qn("w:del")), None) is not None for g in goc):
        loi.append("còn sửa đổi đang theo dõi (Track Changes)")
    if any(next(g.iter(qn("w:commentReference")), None) is not None for g in goc):
        loi.append("còn chú thích (Comment)")
    if any(max(abs(a - b) for a, b in zip(sorted((s.page_width.cm, s.page_height.cm)), A4, strict=True)) > 0.1
           for s in doc.sections):
        loi.append("khổ giấy không phải A4")
    phong = {doc.styles["Normal"].font.name}
    for r in doc.element.body.iter(qn("w:r")):
        x = r.find(f"{qn('w:rPr')}/{qn('w:rFonts')}")
        if x is not None and any((t.text or "").strip() for t in r.iter(qn("w:t"))):
            phong.add(x.get(qn("w:ascii")))
    if len(phong := phong - _PHONG_KY_HIEU - {None}) > 1:
        loi.append(f"dùng nhiều phông chữ: {', '.join(sorted(phong))}")
    return loi
