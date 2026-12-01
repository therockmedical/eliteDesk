"""Tạo file HSMT giả lập cho test (không dùng HSMT thật trong repo)."""

from __future__ import annotations

import unicodedata
import zipfile
from pathlib import Path

import docx
from docx.oxml import OxmlElement

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "C:/Windows/Fonts/arial.ttf",
]


def _mark_header(row) -> None:
    trpr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    trpr.append(el)


def _cell_lines(cell, lines: list[str]) -> None:
    cell.text = lines[0]
    for ln in lines[1:]:
        cell.add_paragraph(ln)


def make_chuong_v_docx(path: Path) -> Path:
    """Chương V giả lập: có các kiểu dòng tiêu đề mà script gốc nhận nhầm thành thông số."""
    d = docx.Document()
    d.add_heading("CHƯƠNG V. YÊU CẦU VỀ KỸ THUẬT", level=1)
    d.add_paragraph("Nhà thầu dự thầu cam kết thực hiện các yêu cầu kỹ thuật chung theo Mẫu số 21D.")
    d.add_paragraph("")  # đoạn rỗng: không đếm
    # chữ tiếng Việt dạng tổ hợp (NFD) → phải được chuẩn hóa NFC
    d.add_paragraph(unicodedata.normalize("NFD", "Yêu cầu về xuất xứ hàng hóa"))

    rows = [
        (["STT"], ["Nội dung yêu cầu kỹ thuật"]),  # hàng 1: tiêu đề bảng
        None,  # hàng 2: gộp ngang "Phần 1: Máy X-quang di động"
        (["I"], ["YÊU CẦU CHUNG"]),
        (["1"], ["- Hàng hóa mới 100%, sản xuất từ năm 2026 trở về sau", "- Nguồn điện: 220V, 50/60Hz",
                 "- Điều kiện môi trường:", "+ Nhiệt độ tối đa: ≥ 30 độ C"]),
        (["II"], ["YÊU CẦU KỸ THUẬT"]),
        (["1"], ["Thiết bị X Quang di động: kỹ thuật số"]),
        (["2"], ["Bộ chuẩn trực:", "- Nguồn sáng: Halogen hoặc LED", "- Kích thước trường chiếu tối đa ≥ 35 x 35 cm"]),
        (["3"], ["- Bảng điều khiển:", "+ Hiển thị: LED hoặc LCD"]),
        (["STT"], ["Nội dung yêu cầu kỹ thuật"]),  # tiêu đề lặp giữa bảng (sang trang)
        (["4"], ["2.3 Tấm nhận ảnh 14x17", "+ Kích thước điểm ảnh: ≤ 140µm", "+ Ổ cứng: ≥ 1TB",
                 "- Dải điện áp: ≤ 40 đến ≥110 kV"]),
        (["III"], ["YÊU CẦU KHÁC"]),
        (["1"], ["- Bảo hành tối thiểu: 12 tháng kể từ ngày nghiệm thu", "- Dải đo: 0-100%"]),
    ]
    t = d.add_table(rows=len(rows), cols=2)
    for i, spec in enumerate(rows):
        r = t.rows[i]
        if spec is None:
            a, b = r.cells
            m = a.merge(b)
            m.text = "Phần 1: Máy X-quang di động"
            continue
        _cell_lines(r.cells[0], spec[0])
        _cell_lines(r.cells[1], spec[1])
    _mark_header(t.rows[0])

    d.add_paragraph("Mẫu số 21C. BẢNG ĐÁP ỨNG")
    f = d.add_table(rows=2, cols=3)
    for c, txt in zip(f.rows[0].cells, ["STT", "Yêu cầu của E-HSMT", "Đặc tính kỹ thuật trong E-HSDT"]):
        c.text = txt
    f.rows[1].cells[1].text = "≥ 5 kW"
    d.add_paragraph("Ghi chú cuối chương.")
    d.save(str(path))
    return path


def _font():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    for p in FONT_CANDIDATES:
        if Path(p).exists():
            try:
                pdfmetrics.registerFont(TTFont("VN", p))
                return "VN"
            except Exception:  # noqa: BLE001, S112 — font hỏng thì thử font khác
                continue
    return None


def make_text_pdf(path: Path, pages: list[list[str]]) -> Path:
    """PDF có lớp chữ; mỗi trang là danh sách dòng. Cần font Unicode cho tiếng Việt."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    font = _font() or "Helvetica"
    c = canvas.Canvas(str(path), pagesize=A4)
    for lines in pages:
        y = 800
        c.setFont(font, 10)
        for ln in lines:
            if ln:
                c.drawString(50, y, ln)
            y -= 14
        c.showPage()
    c.save()
    return path


def has_unicode_font() -> bool:
    return any(Path(p).exists() for p in FONT_CANDIDATES)


def make_scan_pdf(path: Path, n: int = 3) -> Path:
    """PDF chỉ có hình (giả lập bản scan, không lớp chữ)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path), pagesize=A4)
    for _ in range(n):
        c.rect(50, 50, 400, 600, fill=1)
        c.showPage()
    c.save()
    return path


def make_zip(path: Path, files: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return path
