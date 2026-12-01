#!/usr/bin/env python3
"""
split_ehsmt.py — Bộ công cụ chia nhỏ & chuẩn hóa E-HSMT Hàng hóa 1GĐ1T xuất từ Hệ thống e-GP.

Tính năng chính:
1. Cắt bỏ 70-90% trang mẫu cố định (Chương I E-CDNT, Chương III Mục 1, Mẫu 02-15C, Chương VI, Phần 4).
2. Xuất 6 Chunk Markdown gọn nhẹ + Báo cáo Kiểm toán/Làm rõ tự động (00_OVERVIEW_AND_AUDIT.md).
3. Giải nén sạch File_IB*.zip và cả file .rar / .zip lồng bên trong (dùng tar.exe trên Windows).
4. Hỗ trợ lọc theo danh sách Mã phần/lô (--lots) cho các siêu gói hàng trăm lô (như 202 lô / 842 trang).
5. Chạy 8 bộ lọc kiểm toán pháp lý đối chiếu Luật Đấu thầu 2023, NĐ 214/2025, NĐ 349/2026, TT 79/2025 & TT 134/2026.
6. Bóc tách Thông số kỹ thuật (TSKT) thành dạng nguyên tử so sánh được, xuất Excel 3 sheet (TSKT_SO_SANH.xlsx).

Cách dùng:
    py split_ehsmt.py <thu_muc_goi_thau>
    py split_ehsmt.py <thu_muc_goi_thau> --list-lots
    py split_ehsmt.py <thu_muc_goi_thau> --lots PP2600481358,PP2600481359
    py split_ehsmt.py <thu_muc_chua_nhieu_goi> --all
"""

import argparse
import io
import re
import shutil
import subprocess
import sys
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import docx
import fitz  # PyMuPDF
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill


# ---------------------------------------------------------------------------
# Helpers & Data Models
# ---------------------------------------------------------------------------

EGP_FOOTER_RE = re.compile(
    r"(?m)^\s*Tài liệu được in từ Hệ thống e-GP tại địa chỉ https?://muasamcong\.mof\.gov\.vn\s*$"
)
LOT_CODE_RE = re.compile(r"\bPP\d{8,12}\b")


@dataclass
class AuditFinding:
    severity: str  # HIGH | MEDIUM | INFO
    category: str
    title: str
    evidence: str
    legal_basis: str
    action: str


@dataclass
class SpecRow:
    lot_code: str
    lot_name: str
    group: str
    subgroup: str
    param_name: str
    operator: str
    threshold: str
    unit: str
    raw_text: str
    source_ref: str


@dataclass
class PackageContext:
    pkg_dir: Path
    out_dir: Path
    pdf_path: Path
    zip_paths: List[Path]
    total_pages: int = 0
    meta: Dict[str, str] = field(default_factory=dict)
    sections: Dict[str, Tuple[int, int]] = field(default_factory=dict)
    lots: List[Dict[str, str]] = field(default_factory=list)
    selected_lots: List[str] = field(default_factory=list)
    extracted_files: List[Path] = field(default_factory=list)
    findings: List[AuditFinding] = field(default_factory=list)
    spec_rows: List[SpecRow] = field(default_factory=list)


def clean_pdf_page_text(text: str) -> str:
    """Remove e-GP boilerplate footer and standalone page numbers."""
    text = EGP_FOOTER_RE.sub("", text)
    lines = text.splitlines()
    # Drop trailing standalone page number
    while lines and not lines[-1].strip():
        lines.pop()
    if lines and re.fullmatch(r"\d{1,4}", lines[-1].strip()):
        lines.pop()
    return "\n".join(lines).strip()


def decode_zip_filename(name: str) -> str:
    try:
        return name.encode("cp437").decode("utf-8")
    except Exception:
        return name


# ---------------------------------------------------------------------------
# 1. PDF Metadata, Section Boundary Detection & Lot Discovery
# ---------------------------------------------------------------------------

def parse_cover_metadata(doc: fitz.Document) -> Dict[str, str]:
    p0_lines = [l.strip() for l in clean_pdf_page_text(doc[0].get_text("text")).splitlines() if l.strip()]
    meta = {
        "etbmt": "",
        "ten_goi_thau": "",
        "du_an": "",
        "ngay_phat_hanh": "",
        "quyet_dinh": "",
    }
    labels = {
        "Số hiệu gói thầu và số E-TBMT": "etbmt",
        "Tên gói thầu": "ten_goi_thau",
        "Dự án/dự toán mua sắm": "du_an",
        "Phát hành ngày": "ngay_phat_hanh",
        "Ban hành kèm theo quyết định": "quyet_dinh",
    }
    cur_key = None
    for line in p0_lines:
        if line in ("MỤC LỤC", "Chương I. CHỈ DẪN NHÀ THẦU"):
            break
        if line in labels:
            cur_key = labels[line]
            continue
        if cur_key:
            meta[cur_key] = (meta[cur_key] + " " + line).strip()
    return meta


def detect_pdf_sections(doc: fitz.Document) -> Dict[str, Tuple[int, int]]:
    """
    Detect 0-based inclusive page ranges (start, end) of variable sections in e-GP PDF.
    """
    n = len(doc)
    markers = {
        "c2_start": None,
        "c3_start": None,
        "c3_m2_start": None,
        "c3_m3_start": None,
        "c4_start": None,
        "c4_m02_start": None,
        "m04a_page": None,
        "c5_start": None,
        "c6_start": None,
        "c7_start": None,
        "p3b_c7_start": None,
        "p4_start": None,
    }

    for i in range(n):
        txt = doc[i].get_text("text")
        lines = [l.strip() for l in txt.splitlines() if l.strip()]
        # Skip TOC pages (p.1-8)
        if i < 6:
            continue
        for s in lines:
            if markers["c2_start"] is None and re.match(r"^Chương\s+II\.\s*BẢNG DỮ LIỆU", s, re.I):
                markers["c2_start"] = i
            elif markers["c3_start"] is None and re.match(r"^Chương\s+III\.\s*TIÊU CHUẨN ĐÁNH GIÁ", s, re.I):
                markers["c3_start"] = i
            elif markers["c3_start"] is not None and markers["c3_m2_start"] is None and re.match(r"^Mục\s+2\.\s*Tiêu chuẩn đánh giá về năng lực", s, re.I):
                markers["c3_m2_start"] = i
            elif markers["c3_m2_start"] is not None and markers["c3_m3_start"] is None and re.match(r"^Mục\s+3\.\s*Tiêu chuẩn đánh giá về kỹ thuật", s, re.I):
                markers["c3_m3_start"] = i
            elif markers["c4_start"] is None and re.match(r"^Chương\s+IV[:\.\s]+BIỂU MẪU", s, re.I):
                markers["c4_start"] = i
            elif markers["c4_start"] is not None and markers["c4_m02_start"] is None and re.match(r"^Mẫu số\s+02[AB]\b", s, re.I):
                markers["c4_m02_start"] = i
            elif markers["m04a_page"] is None and re.match(r"^Mẫu số\s+04A\b", s, re.I) and "BẢO LÃNH DỰ THẦU" in txt:
                markers["m04a_page"] = i
            elif markers["c4_start"] is not None and markers["c5_start"] is None and re.match(r"^Chương\s+V\.\s*YÊU CẦU VỀ KỸ THUẬT", s, re.I):
                markers["c5_start"] = i
            elif markers["c5_start"] is not None and markers["c6_start"] is None and re.match(r"^Chương\s+VI\.\s*ĐIỀU KIỆN CHUNG CỦA HỢP ĐỒNG", s, re.I):
                markers["c6_start"] = i
            elif markers["c6_start"] is not None and markers["c7_start"] is None and re.match(r"^Chương\s+VII\.\s*ĐIỀU KIỆN CỤ THỂ CỦA HỢP ĐỒNG", s, re.I):
                markers["c7_start"] = i
            elif markers["c7_start"] is not None and markers["p3b_c7_start"] is None and re.match(r"^Chương\s+VII\.\s*ĐIỀU KIỆN CỤ THỂ CỦA THỎA THUẬN KHUNG", s, re.I):
                markers["p3b_c7_start"] = i
            elif markers["c7_start"] is not None and markers["p4_start"] is None and re.match(r"^Phần\s+4\.\s*BIỂU MẪU HỢP ĐỒNG", s, re.I):
                markers["p4_start"] = i

    sections: Dict[str, Tuple[int, int]] = {}
    if markers["c2_start"] is not None and markers["c3_start"] is not None:
        sections["chuong_2_ebdl"] = (markers["c2_start"], markers["c3_start"] - 1)
    if markers["c3_m2_start"] is not None and markers["c3_m3_start"] is not None:
        sections["chuong_3_muc_2"] = (markers["c3_m2_start"], markers["c3_m3_start"] - 1)
    if markers["c3_m3_start"] is not None and markers["c4_start"] is not None:
        sections["chuong_3_muc_3_4_stub"] = (markers["c3_m3_start"], markers["c4_start"] - 1)
    if markers["c4_start"] is not None and markers["c4_m02_start"] is not None:
        sections["chuong_4_mau_01"] = (markers["c4_start"], markers["c4_m02_start"] - 1)
    if markers["m04a_page"] is not None:
        sections["mau_04a"] = (markers["m04a_page"], min(markers["m04a_page"] + 2, n - 1))
    if markers["c7_start"] is not None:
        c7_end = (markers["p4_start"] - 1) if markers["p4_start"] is not None else (n - 1)
        sections["chuong_7_edkct"] = (markers["c7_start"], c7_end)
    if markers["p3b_c7_start"] is not None:
        sections["phan_3b_ttk"] = (markers["p3b_c7_start"], (markers["p4_start"] - 1) if markers["p4_start"] else (n - 1))

    return sections


def extract_lots_from_ebdl(doc: fitz.Document, c2_range: Tuple[int, int]) -> List[Dict[str, str]]:
    """Extract lot codes, names, and bid security values from E-BDL 18.2."""
    text = "\n".join(clean_pdf_page_text(doc[p].get_text("text")) for p in range(c2_range[0], c2_range[1] + 1))
    # Locate standalone heading line "E-CDNT 18.2" (skip inline mentions like "mục E-CDNT 18.2 Chương này")
    m = re.search(r"^E-CDNT\s+18\.2\s*$(.*?)^(?:E-CDNT\s+18\.4|E-CDNT\s+28\.4|\Z)", text, flags=re.S | re.M)
    block = m.group(1) if m else text
    lines = [l.strip() for l in block.splitlines() if l.strip()]

    lots = []
    seen = set()
    i = 0
    while i < len(lines):
        m_lot = LOT_CODE_RE.search(lines[i])
        if m_lot:
            code = m_lot.group(0)
            if code in seen:
                i += 1
                continue
            seen.add(code)
            # Gather following lines until next lot number/code or money value
            name_parts = []
            bid_sec = ""
            j = i + 1
            while j < len(lines) and j < i + 12:
                ln = lines[j]
                if LOT_CODE_RE.search(ln) or ln.startswith("Đối với nhà thầu có tên"):
                    break
                if re.fullmatch(r"[\d\.]{5,18}", ln):
                    bid_sec = ln
                    j += 1
                    break
                if not re.fullmatch(r"\d{1,3}", ln):
                    name_parts.append(ln)
                j += 1
            lots.append({
                "code": code,
                "name": " ".join(name_parts).strip(),
                "bid_security_vnd": bid_sec,
            })
            i = j
        else:
            i += 1
    return lots


def extract_pdf_range_markdown(
    doc: fitz.Document,
    page_range: Tuple[int, int],
    selected_lots: Optional[List[str]] = None,
    keep_head_pages: int = 3,
) -> str:
    """
    Extract text from PDF pages. If selected_lots is set and the range is large (> 15 pages),
    keep the first `keep_head_pages` general pages plus ONLY pages containing any selected lot code.
    """
    s, e = page_range
    total = e - s + 1
    out = []
    kept = 0
    skipped = 0

    for p in range(s, e + 1):
        txt = clean_pdf_page_text(doc[p].get_text("text"))
        if selected_lots and total > 15 and (p - s) >= keep_head_pages:
            # Keep page if it mentions any selected lot OR has no lot codes at all (general footnotes/ending)
            has_any_lot = bool(LOT_CODE_RE.search(txt))
            has_selected = any(lot in txt for lot in selected_lots)
            if has_any_lot and not has_selected:
                skipped += 1
                continue
        kept += 1
        out.append(f"<!-- PDF trang {p + 1} -->\n\n{txt}")

    header = f"> *Trích từ PDF hệ thống: trang {s + 1}–{e + 1} (giữ {kept}/{total} trang"
    if skipped:
        header += f", đã lọc bỏ {skipped} trang thuộc các phần/lô không tham dự"
    header += ").*\n\n"
    return header + "\n\n---\n\n".join(out)


# ---------------------------------------------------------------------------
# 2. Attachment Extraction (ZIP + Nested RAR/ZIP) & Parsing (DOCX / PDF / XLSX)
# ---------------------------------------------------------------------------

def extract_attachments(pkg_dir: Path, extract_root: Path) -> List[Path]:
    if extract_root.exists():
        shutil.rmtree(extract_root)
    extract_root.mkdir(parents=True, exist_ok=True)

    for zpath in sorted(pkg_dir.glob("*.zip")):
        with zipfile.ZipFile(zpath, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                decoded = decode_zip_filename(info.filename)
                target = extract_root / Path(decoded).name
                # Avoid name collision
                if target.exists():
                    target = extract_root / f"{target.stem}_{abs(hash(decoded)) % 1000}{target.suffix}"
                target.write_bytes(zf.read(info))

    # Extract nested .rar or .zip archives (e.g., Chương V2511.rar)
    nested_archives = list(extract_root.glob("*.rar")) + list(extract_root.glob("*.zip"))
    for arc in nested_archives:
        sub_dir = extract_root / arc.stem
        sub_dir.mkdir(parents=True, exist_ok=True)
        extracted_ok = False
        if arc.suffix.lower() == ".zip":
            with zipfile.ZipFile(arc, "r") as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    decoded = decode_zip_filename(info.filename)
                    dest = sub_dir / Path(decoded).name
                    dest.write_bytes(zf.read(info))
            extracted_ok = True
        else:
            # Try Windows built-in tar.exe, PATH 7z/unrar, and default Windows install paths
            unrar_bins = [
                shutil.which("unrar"),
                r"C:\Program Files\WinRAR\UnRAR.exe",
                r"C:\Program Files (x86)\WinRAR\UnRAR.exe",
            ]
            sevenz_bins = [
                shutil.which("7z"),
                r"C:\Program Files\7-Zip\7z.exe",
                r"C:\Program Files (x86)\7-Zip\7z.exe",
            ]
            candidate_cmds = []
            for b in unrar_bins:
                if b and Path(b).exists():
                    candidate_cmds.append([b, "x", "-y", "-o+", str(arc), str(sub_dir) + "\\"])
            for b in sevenz_bins:
                if b and Path(b).exists():
                    candidate_cmds.append([b, "x", "-y", f"-o{sub_dir}", str(arc)])
            if shutil.which("tar"):
                candidate_cmds.append(["tar", "-xf", str(arc), "-C", str(sub_dir)])

            for cmd in candidate_cmds:
                res = subprocess.run(cmd, capture_output=True, text=True)
                if res.returncode == 0 and any(sub_dir.rglob("*")):
                    extracted_ok = True
                    break
        if not extracted_ok:
            print(f"  ⚠️ Không giải nén được tệp nén lồng: {arc.name} (hãy giải nén thủ công bằng WinRAR/7-Zip)")

    files = [
        f for f in sorted(extract_root.rglob("*"))
        if f.is_file()
        and not f.name.startswith("~$")
        and f.suffix.lower() not in (".rar", ".zip")
    ]
    return files


def docx_table_to_markdown(tb) -> str:
    rows = []
    for r in tb.rows:
        cells = [c.text.strip().replace("\n", " ").replace("|", "\\|") for c in r.cells]
        rows.append(cells)
    if not rows:
        return ""
    ncols = max(len(r) for r in rows)
    norm_rows = [r + [""] * (ncols - len(r)) for r in rows]
    lines = [
        "| " + " | ".join(norm_rows[0]) + " |",
        "| " + " | ".join(["---"] * ncols) + " |",
    ]
    for r in norm_rows[1:]:
        lines.append("| " + " | ".join(r) + " |")
    return "\n".join(lines)


def classify_attachment(f: Path) -> str:
    low = f.name.lower()
    if any(k in low for k in ("mục 3", "muc 3", "mục 4", "muc 4", "chương iii", "chuong iii", "tieu chuan", "tiêu chuẩn")):
        return "muc_3_4"
    return "chuong_5"


def read_attachment_as_markdown(f: Path) -> str:
    ext = f.suffix.lower()
    if ext == ".docx":
        try:
            d = docx.Document(f)
        except Exception as ex:
            return f"## ⚠️ Không đọc được `{f.name}` ({type(ex).__name__}: kiểm tra thủ công trong `attachments_extracted/`)"
        parts = [f"## Tệp đính kèm: `{f.name}`\n"]
        for p in d.paragraphs:
            if p.text.strip():
                parts.append(p.text.strip())
        for ti, tb in enumerate(d.tables, 1):
            parts.append(f"\n### Bảng {ti} (`{f.name}` — {len(tb.rows)} dòng × {len(tb.columns)} cột)\n")
            parts.append(docx_table_to_markdown(tb))
        return "\n\n".join(parts)
    elif ext == ".pdf":
        doc = fitz.open(f)
        parts = [f"## Tệp đính kèm PDF: `{f.name}` ({len(doc)} trang)\n"]
        for i in range(len(doc)):
            t = doc[i].get_text("text").strip()
            if t:
                parts.append(f"### Trang {i + 1}\n\n{t}")
        doc.close()
        return "\n\n".join(parts)
    elif ext in (".xlsx", ".xlsm"):
        wb = openpyxl.load_workbook(f, data_only=True)
        parts = [f"## Tệp đính kèm Excel: `{f.name}`\n"]
        for sname in wb.sheetnames:
            ws = wb[sname]
            rows = []
            for row in ws.iter_rows(values_only=True):
                vals = ["" if v is None else str(v).strip().replace("\n", " ").replace("|", "\\|") for v in row]
                if any(vals):
                    rows.append(vals)
            if rows:
                ncols = max(len(r) for r in rows)
                parts.append(f"### Sheet: `{sname}` ({len(rows)} dòng)\n")
                header = rows[0] + [""] * (ncols - len(rows[0]))
                md = ["| " + " | ".join(header) + " |", "| " + " | ".join(["---"] * ncols) + " |"]
                for r in rows[1:]:
                    rr = r + [""] * (ncols - len(r))
                    md.append("| " + " | ".join(rr) + " |")
                parts.append("\n".join(md))
        return "\n\n".join(parts)
    else:
        return f"## Tệp đính kèm khác: `{f.name}` *(không hỗ trợ đọc tự động định dạng `{ext}`)*"


# ---------------------------------------------------------------------------
# 3. Atomic Technical Specification Extractor (Chunk 4 vs Chunk 5 + Excel)
# ---------------------------------------------------------------------------

UNIT_PAT = re.compile(
    r"\b(kW|MW|kV|mV|V|mA|A|mAs|Hz|kHz|MHz|GHz|mm|cm|m|µm|nm|kg|g|mg|ml|mL|L|lít|°C|độ C|%|W|VA|dB|inch|pixel|px|fps|dpi|Mbps|Gbps|GB|TB|tháng|năm|ngày|giờ|phút|giây|bộ|cái|tấm|chiếc|hộp|test|lọ|chai)\b",
    re.I,
)


def parse_operator_and_value(text: str) -> Tuple[str, str, str, str]:
    """
    Split a spec bullet into (param_name, operator, threshold, unit).
    Example: '- Công suất máy phát tia tối đa: ≥ 5 kW'
      -> ('Công suất máy phát tia tối đa', '>=', '≥ 5 kW', 'kW')
    """
    clean = re.sub(r"^[\-\+\*\•\·\s]+", "", text).strip()
    if ":" in clean:
        left, right = clean.split(":", 1)
        param_name = left.strip()
        val = right.strip()
    else:
        # Check if operator appears inline without colon, e.g. 'Kích thước trường chiếu tối đa ≥ 35 x 35 cm'
        m_op = re.search(r"(≥|>=|≤|<=|>|<)", clean)
        if m_op:
            param_name = clean[: m_op.start()].strip()
            val = clean[m_op.start() :].strip()
        else:
            param_name = clean[:80]
            val = clean

    # Detect operator
    op = "Bắt buộc"
    if re.search(r"(?:từ|≤|<=).*?(?:đến|tới|-|–).*?(?:≥|>=)", val, re.I) or re.search(r"\d+\s*[-–]\s*\d+", val):
        op = "Min-Max"
    elif "≥" in val or ">=" in val or re.search(r"\b(tối thiểu|không nhỏ hơn|ít nhất|trở lên|từ năm)\b", val, re.I):
        op = ">="
    elif "≤" in val or "<=" in val or re.search(r"\b(tối đa|không quá|không lớn hơn|trở xuống)\b", val, re.I):
        op = "<="
    elif ">" in val:
        op = ">"
    elif "<" in val:
        op = "<"
    elif re.search(r"\d", val):
        op = "="

    m_u = UNIT_PAT.search(val)
    unit = m_u.group(1) if m_u else ""
    return param_name, op, val, unit


def split_chuong_5_docx(
    f: Path, selected_lots: Optional[List[str]] = None
) -> Tuple[str, str, List[SpecRow]]:
    """
    Separate Chương V .docx into:
    - general_and_forms_md (Chunk 4: Intro, General requirements, custom Mẫu 21A-21D)
    - tskt_md (Chunk 5: Detailed spec tables)
    - atomic spec rows for Excel
    """
    try:
        d = docx.Document(f)
    except Exception as ex:
        warn = f"## ⚠️ Không đọc được `{f.name}` ({type(ex).__name__}: có thể là file Word định dạng cũ hoặc tệp hỏng — mở trực tiếp trong thư mục `attachments_extracted/`)"
        return warn, "", []
    general_parts = [f"## Phần yêu cầu chung & biểu mẫu bổ sung trong `{f.name}`\n"]
    for p in d.paragraphs:
        if p.text.strip():
            general_parts.append(p.text.strip())

    tskt_parts = [f"## Bảng Thông số kỹ thuật từ `{f.name}`\n"]
    spec_rows: List[SpecRow] = []

    for ti, tb in enumerate(d.tables, 1):
        nrows = len(tb.rows)
        ncols = len(tb.columns)
        header_txt = " ".join(c.text.strip().lower() for c in tb.rows[0].cells)

        # Heuristic: Large 2-col table OR table with TSKT/cấu hình/mã phần keywords is a Spec Table
        is_custom_form_table = any(
            k in header_txt
            for k in (
                "tên nhà thầu",
                "tên và số ký hiệu hợp đồng",
                "đặc tính kỹ thuật trong e-hsdt",
                "nội dung e-hsdt",
                "người cam kết",
            )
        )
        is_spec_table = (not is_custom_form_table) and (
            (ncols == 2 and nrows >= 10)
            or any(k in header_txt for k in ("mã phần", "thông số", "yêu cầu cấu hình", "tính năng", "đặc tính kỹ thuật"))
        )

        if not is_spec_table:
            general_parts.append(f"\n### Biểu mẫu phụ — Bảng {ti} ({nrows}×{ncols})\n")
            general_parts.append(docx_table_to_markdown(tb))
            continue

        # Parse atomic specs from this spec table
        cur_lot_code = "CHUNG"
        cur_lot_name = f.stem
        cur_group = "Yêu cầu kỹ thuật"
        cur_subgroup = ""
        kept_md_rows = []

        for ri, row in enumerate(tb.rows):
            cells = [c.text.strip().replace("\n", " ") for c in row.cells]
            col0 = cells[0] if len(cells) >= 1 else ""
            col1 = cells[1] if len(cells) >= 2 else ""
            full_line = " | ".join(c for c in cells if c)
            if not full_line or ri == 0 and any(k in full_line.lower() for k in ("mã phần (lô)", "stt")):
                continue

            # Detect Lot header row (e.g., PP2600507468 – Phần 1: Máy X-quang di động)
            m_lot = LOT_CODE_RE.search(full_line)
            if m_lot:
                cur_lot_code = m_lot.group(0)
                cur_lot_name = col1 or full_line
                cur_group = "Yêu cầu chung"
                cur_subgroup = ""
                if not selected_lots or cur_lot_code in selected_lots:
                    kept_md_rows.append(f"\n### {cur_lot_name}\n")
                continue

            if selected_lots and cur_lot_code != "CHUNG" and cur_lot_code not in selected_lots:
                continue

            body_cell = col1 if ncols == 2 else " | ".join(cells[1:])
            if not body_cell:
                continue

            # Detect major group row (ALL CAPS like YÊU CẦU CHUNG / YÊU CẦU CẤU HÌNH / YÊU CẦU KỸ THUẬT)
            if body_cell.isupper() and len(body_cell) < 90:
                cur_group = body_cell.title()
                cur_subgroup = ""
                kept_md_rows.append(f"\n#### {body_cell}\n")
                continue

            # Detect subgroup header (no leading bullet, ends with ':' or short component title without numbers/operators)
            is_bullet = bool(re.match(r"^[\-\+\*\•\·]", body_cell))
            if not is_bullet and (body_cell.endswith(":") or (len(body_cell) < 55 and not re.search(r"\d|≥|≤|%", body_cell))):
                cur_subgroup = body_cell.rstrip(":.").strip()
                kept_md_rows.append(f"- **{cur_subgroup}**")
                continue

            # Atomic spec line
            pname, op, val, unit = parse_operator_and_value(body_cell)
            spec_rows.append(
                SpecRow(
                    lot_code=cur_lot_code,
                    lot_name=cur_lot_name,
                    group=cur_group,
                    subgroup=cur_subgroup,
                    param_name=pname,
                    operator=op,
                    threshold=val,
                    unit=unit,
                    raw_text=body_cell,
                    source_ref=f"{f.name} | Bảng {ti}, Dòng {ri + 1}",
                )
            )
            kept_md_rows.append(f"  - `{op}` {body_cell}")

        if kept_md_rows:
            tskt_parts.append(f"### Bảng {ti} (`{f.name}`)\n" + "\n".join(kept_md_rows))

    return "\n\n".join(general_parts), "\n\n".join(tskt_parts), spec_rows


def extract_specs_from_chuong_5_pdf(
    f: Path, selected_lots: Optional[List[str]] = None
) -> Tuple[str, str, List[SpecRow]]:
    """Parse PDF Chương V into general chunk + atomic spec rows."""
    doc = fitz.open(f)
    full_lines = []
    for pno in range(len(doc)):
        for ln in doc[pno].get_text("text").splitlines():
            s = ln.strip()
            if s:
                full_lines.append((pno + 1, s))
    doc.close()

    general_md = [f"## Chương V (PDF): `{f.name}` ({len(full_lines)} dòng văn bản)\n"]
    tskt_md = [f"## Bảng/Danh mục Thông số kỹ thuật trích từ PDF `{f.name}`\n"]
    spec_rows: List[SpecRow] = []

    cur_lot_code = "CHUNG"
    cur_lot_name = f.stem
    cur_group = "Yêu cầu kỹ thuật"

    for pno, s in full_lines:
        m_lot = LOT_CODE_RE.search(s)
        if m_lot:
            cur_lot_code = m_lot.group(0)
            cur_lot_name = s
            continue
        if selected_lots and cur_lot_code != "CHUNG" and cur_lot_code not in selected_lots:
            continue

        if re.match(r"^[\-\+\*\•]", s) and (":" in s or re.search(r"≥|≤|>=|<=|%|\d", s)):
            pname, op, val, unit = parse_operator_and_value(s)
            spec_rows.append(
                SpecRow(
                    lot_code=cur_lot_code,
                    lot_name=cur_lot_name,
                    group=cur_group,
                    subgroup="",
                    param_name=pname,
                    operator=op,
                    threshold=val,
                    unit=unit,
                    raw_text=s,
                    source_ref=f"{f.name} | Trang {pno}",
                )
            )
            tskt_md.append(f"- [tr.{pno}] `{op}` {s}")
        else:
            general_md.append(f"[tr.{pno}] {s}")

    return "\n".join(general_md), "\n".join(tskt_md), spec_rows


# ---------------------------------------------------------------------------
# 4. Automated 8-Rule Legal Audit Engine (Wiki-Grounded)
# ---------------------------------------------------------------------------

def run_automated_audit(
    ctx: PackageContext,
    ebdl_text: str,
    mau01_text: str,
    mau04a_text: str,
    muc34_text: str,
    c5_general_text: str,
    c5_tskt_text: str,
    edkct_text: str,
) -> List[AuditFinding]:
    findings: List[AuditFinding] = []
    c5_all = c5_general_text + "\n" + c5_tskt_text
    c5_low = re.sub(r"\s+", " ", c5_all.lower())
    ebdl_low = re.sub(r"\s+", " ", ebdl_text.lower())
    m01_low = re.sub(r"\s+", " ", mau01_text.lower())
    mau04a_low = re.sub(r"\s+", " ", mau04a_text.lower())
    muc34_low = re.sub(r"\s+", " ", muc34_text.lower())

    # Rule 1: Bid security < 50M VND vs E-BDL 10.8 requiring scan 04A/04B
    small_lots = []
    for lt in ctx.lots:
        if ctx.selected_lots and lt["code"] not in ctx.selected_lots:
            continue
        raw_num = lt["bid_security_vnd"].replace(".", "").replace(",", "")
        if raw_num.isdigit() and int(raw_num) < 50_000_000:
            small_lots.append(f"{lt['code']} ({lt['bid_security_vnd']}đ)")
    if small_lots and re.search(r"mẫu số 04a|bảo lãnh dự thầu", ebdl_low.split("e-cdnt 10.8")[-1][:2500] if "e-cdnt 10.8" in ebdl_low else ""):
        findings.append(
            AuditFinding(
                severity="HIGH",
                category="Mâu thuẫn Bảo đảm dự thầu",
                title="Giá trị bảo đảm dự thầu < 50 triệu đồng nhưng E-BDL 10.8 vẫn liệt kê nộp Scan Mẫu 04A/04B",
                evidence=f"Các phần/lô có bảo đảm dự thầu < 50 triệu: {', '.join(small_lots[:6])}{'...' if len(small_lots) > 6 else ''}.",
                legal_basis="E-CDNT 18.1 & 18.8 Mẫu 4A (TT 79/2025): Bảo đảm dự thầu < 50 triệu chỉ cần cam kết trong đơn dự thầu (trừ diện vi phạm Điều 20 NĐ 214 nộp gấp 3 lần).",
                action="Gửi làm rõ xác nhận nhà thầu không thuộc diện vi phạm Điều 20 NĐ 214 thì không bắt buộc nộp thư bảo lãnh ngân hàng Mẫu 04A/04B.",
            )
        )

    # Rule 2: Mẫu 04A on e-GP missing TT 134/2026 clause 5 ("thương thảo hợp đồng")
    if mau04a_low:
        has_bhbl = "chứng nhận bảo hiểm bảo lãnh" in mau04a_low
        has_tt = "thương thảo hợp đồng" in mau04a_low
        if not has_bhbl or not has_tt:
            missing = []
            if not has_bhbl:
                missing.append("Chứng nhận bảo hiểm bảo lãnh")
            if not has_tt:
                missing.append("cam kết trường hợp từ chối thương thảo hợp đồng trong 05 ngày làm việc (Mục 5)")
            findings.append(
                AuditFinding(
                    severity="MEDIUM",
                    category="Cập nhật Thông tư 134/2026",
                    title="Mẫu số 04A trong PDF hệ thống e-GP chưa cập nhật đủ nội dung mới theo TT 134/2026",
                    evidence=f"Kiểm tra Mẫu 04A thiếu: {', '.join(missing)}.",
                    legal_basis="Điểm a, b Khoản 3 Điều 6 Thông tư 134/2026/TT-BTC (hiệu lực 09/09/2026) sửa Mẫu 04A/04B TT 79.",
                    action="Nếu phần/lô dự thầu phải nộp bảo lãnh (≥ 50 triệu), trao đổi với ngân hàng & làm rõ với CĐT để dùng đúng bản chuẩn 7/8 điều khoản của TT 134/2026.",
                )
            )

    # Rule 3: Extra legal / financial / experience docs demanded outside Webform (Điều 26.3 & 27.1 TT 79)
    extra_doc_hits = []
    ebdl_108 = ebdl_low.split("e-cdnt 10.8")[-1].split("e-cdnt 12.1")[0] if "e-cdnt 10.8" in ebdl_low else ""
    for kw, label in [
        ("giấy phép kinh doanh", "Scan ĐKKD"),
        ("báo cáo tài chính", "Scan BCTC"),
        ("nghĩa vụ kê khai thuế", "Scan chứng minh thuế"),
        ("tờ khai hải quan", "Tờ khai hải quan cho HĐ tương tự"),
        ("mẫu 21a", "Mẫu kê khai nhà thầu riêng (21A)"),
        ("mẫu 21b", "Mẫu tổng hợp HĐ tương tự riêng (21B)"),
    ]:
        if kw in ebdl_108 or kw in c5_general_text.lower():
            extra_doc_hits.append(label)
    if extra_doc_hits:
        findings.append(
            AuditFinding(
                severity="HIGH",
                category="Hồ sơ ngoài Webform (Điều 26.3 TT 79)",
                title="E-BDL 10.8 / Chương V yêu cầu thêm hồ sơ tư cách pháp nhân, BCTC, thuế hoặc bảng HĐ tương tự ngoài Webform",
                evidence=f"Phát hiện yêu cầu: {', '.join(extra_doc_hits)}.",
                legal_basis="Khoản 3 Điều 26 & Khoản 1 Điều 27 TT 79/2025: Tư cách hợp lệ, BCTC/thuế từ 2021 do Hệ thống tự trích xuất; không được đặt thêm yêu cầu năng lực ngoài webform.",
                action="Gửi làm rõ: xác nhận nếu có sai khác giữa file Excel/Scan bổ sung với Webform thì lấy Webform làm gốc (E-CDNT 29.5(e)); đồng thời vẫn cân nhắc nộp kèm để tránh bị tổ chuyên gia đánh trượt nhầm.",
            )
        )

    # Rule 4: Origin (Xuất xứ) cross-check
    if "theo yêu cầu kỹ thuật tại chương v" in m01_low or "theo chương v" in m01_low:
        has_g7_eu = bool(re.search(r"\b(g7|eu|châu âu|oecd|g20)\b", c5_low))
        has_vn_clause = "xuất xứ việt nam" in c5_low
        ev = "Cột Xuất xứ tại Mẫu 01A/01B ghi 'Theo Chương V' thay vì ghi trực tiếp trên Webform."
        if has_g7_eu and not has_vn_clause:
            ev += " Trong Chương V có yêu cầu nhóm nước (G7/EU/...) nhưng không ghi kèm quyền chào xuất xứ Việt Nam."
        findings.append(
            AuditFinding(
                severity="HIGH",
                category="Mâu thuẫn Yêu cầu Xuất xứ",
                title="Quy định Xuất xứ không ghi trực tiếp trên Mẫu 01A/01B hoặc thiếu điều khoản chấp nhận xuất xứ Việt Nam",
                evidence=ev,
                legal_basis="Khoản 2 Điều 44 Luật Đấu thầu & E-CDNT 15.6 Mẫu 4A: Yêu cầu xuất xứ phải ghi tại Mẫu 01A/B/C và luôn chấp nhận hàng hóa xuất xứ Việt Nam kể cả khi nhóm nước không có Việt Nam.",
                action="Hỏi làm rõ danh mục phần/lô nào yêu cầu xuất xứ nhóm nước (chỉ máy chính hay cả phụ kiện) và xác nhận hàng xuất xứ Việt Nam vẫn hợp lệ.",
            )
        )

    # Rule 5: Mẫu 01E ("Không") vs hidden spare-parts / maintenance quotes in Chương V
    m01e_no = bool(re.search(r"mẫu số 01e.*?không", m01_low, flags=re.S))
    hidden_quotes = []
    if "báo giá chi tiết các phụ kiện" in c5_low or "vật tư thay thế" in c5_low and "báo giá" in c5_low:
        hidden_quotes.append("Báo giá phụ kiện/vật tư thay thế")
    if "báo giá chi phí bảo trì" in c5_low:
        hidden_quotes.append("Báo giá chi phí bảo trì sau bảo hành")
    if m01e_no and hidden_quotes:
        findings.append(
            AuditFinding(
                severity="HIGH",
                category="Mâu thuẫn Phụ tùng & Báo giá ẩn",
                title="Mẫu 01E tắt ('Không yêu cầu phụ tùng') nhưng Chương V yêu cầu kèm bảng báo giá phụ kiện/bảo trì",
                evidence=f"Mẫu 01E ghi Không, nhưng Chương V đòi: {', '.join(hidden_quotes)}.",
                legal_basis="Chương IV Mẫu 4A: Không bật Mẫu 01E thì không có Webform Mẫu 14A/14B; cần rõ có bắt buộc nộp trong E-HSDT và có tính vào giá so sánh không.",
                action="Hỏi làm rõ: 2 bảng báo giá này là bắt buộc đính kèm trong E-HSDT (nộp ở mục nào) hay chỉ cam kết cung cấp khi thương thảo/ký hợp đồng, và không cộng vào giá dự thầu.",
            )
        )

    # Rule 6: Hidden cost & Fixed-price contract risk
    hidden_costs = []
    for kw, lbl in [
        ("kiểm định", "Chi phí kiểm định/hiệu chuẩn (nhà thầu chịu)"),
        ("an toàn bức xạ", "Kiểm định an toàn bức xạ"),
        ("thương lượng để xem xét điều chỉnh lại giá", "Điều khoản thương lượng lại giá trái Hợp đồng trọn gói"),
    ]:
        if kw in c5_low:
            hidden_costs.append(lbl)
    if hidden_costs:
        findings.append(
            AuditFinding(
                severity="MEDIUM",
                category="Chi phí ẩn & Rủi ro Hợp đồng",
                title="Phát hiện nghĩa vụ chi phí ẩn hoặc điều khoản điều chỉnh giá bất thường trong Chương V",
                evidence=f"Ghi nhận: {', '.join(hidden_costs)}.",
                legal_basis="Điều 64 Luật Đấu thầu & E-ĐKCT 11.1–11.2: Hợp đồng trọn gói có giá cố định trong suốt thời gian thực hiện; mọi chi phí kiểm định phải tính đủ vào giá chào.",
                action="Bộ phận làm giá tính đủ chi phí kiểm định/hiệu chuẩn vào đơn giá; bộ phận Pháp chế rà soát điều khoản điều chỉnh giá trước khi ký cam kết.",
            )
        )

    # Rule 7: Giấy phép bán hàng (E-BDL 16.2) & Format requirements (highlight / sub-folders)
    if "có yêu cầu giấy phép bán hàng" in ebdl_low:
        findings.append(
            AuditFinding(
                severity="INFO",
                category="Giấy phép bán hàng (E-BDL 16.2)",
                title="Gói thầu có yêu cầu Giấy phép bán hàng / Ủy quyền của NSX",
                evidence="E-BDL 16.2 bật 'Có yêu cầu' (kiểm tra danh sách phần/lô áp dụng trong 01_E_BDL.md).",
                legal_basis="E-BDL 16.2 Mẫu 4A (TT 79): Nhà thầu KHÔNG bắt buộc đính kèm trong E-HSDT và không bị loại nếu thiếu khi dự thầu; chỉ bắt buộc xuất trình trước khi ký hợp đồng.",
                action="Liên hệ hãng/nhà phân phối giữ thư ủy quyền sớm; nếu E-HSMT có chỗ nào đe dọa loại nếu thiếu trong E-HSDT thì gửi làm rõ bác bỏ ngay.",
            )
        )

    if "highlight" in muc34_low or "sub-folder" in muc34_low:
        findings.append(
            AuditFinding(
                severity="INFO",
                category="Quy cách trình bày hồ sơ kỹ thuật",
                title="Mục 3 Chương III yêu cầu tách Sub-Folder theo từng mặt hàng và Highlight thông số trên Catalô",
                evidence="Phát hiện yêu cầu tách riêng file PDF từng tài liệu và dùng công cụ đánh dấu (highlight) trong Mục 3 Chương III.",
                legal_basis="Mục 3 Chương III đính kèm — nếu gộp chung 1 file hoặc không đặt tên đúng tham chiếu sẽ gây bất lợi khi tổ chuyên gia chấm thầu.",
                action="Đưa yêu cầu tách Sub-Folder + đặt tên file khớp Bảng đáp ứng + Highlight Catalô vào Checklist Tầng A bắt buộc kiểm tra trước khi nộp.",
            )
        )

    # Rule 8: Ambiguous installation completion date in Mẫu 01D
    if "cho đến khi thiết bị đưa vào sử dụng" in m01_low:
        findings.append(
            AuditFinding(
                severity="INFO",
                category="Tiến độ dịch vụ liên quan (Mẫu 01D)",
                title="Ngày hoàn thành dịch vụ lắp đặt tại Mẫu 01D ghi định tính, chưa chốt số ngày cụ thể",
                evidence="Mẫu 01D ghi: 'Cho đến khi thiết bị đưa vào sử dụng, đơn vị có thể sử dụng được thiết bị'.",
                legal_basis="Ghi chú (2) Mẫu 01D Chương IV Mẫu 4A: Ngày hoàn thành dịch vụ phải khớp hợp lý với Ngày giao hàng tại Mẫu 01A.",
                action="Làm rõ thời gian lắp đặt, chạy thử, đào tạo đã nằm trọn trong tổng thời gian thực hiện gói thầu (VD: ≤ 150 ngày) hay tính cộng thêm sau ngày giao hàng.",
            )
        )

    return findings


# ---------------------------------------------------------------------------
# 5. Excel Workbook Generator (Checklist | Audit_LamRo | TSKT_SoSanh)
# ---------------------------------------------------------------------------

def write_excel_workbook(ctx: PackageContext, xlsx_path: Path):
    wb = openpyxl.Workbook()

    hdr_fill = PatternFill("solid", fgColor="1F4E78")
    hdr_font = Font(bold=True, color="FFFFFF", size=11)
    high_fill = PatternFill("solid", fgColor="FCE4D6")
    med_fill = PatternFill("solid", fgColor="FFF2CC")
    info_fill = PatternFill("solid", fgColor="E2EFDA")
    wrap_top = Alignment(vertical="top", wrap_text=True)

    def style_header(ws, widths):
        ws.freeze_panes = "A2"
        for col_idx, w in enumerate(widths, 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = hdr_fill
            cell.font = hdr_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            col_letter = openpyxl.utils.get_column_letter(col_idx)
            ws.column_dimensions[col_letter].width = w
        ws.row_dimensions[1].height = 28

    # --- Sheet 1: Checklist_NopThau ---
    ws1 = wb.active
    ws1.title = "Checklist_NopThau"
    ws1.append(["Tầng", "Hạng mục hồ sơ", "Hình thức nộp", "Nguồn quy định", "Lưu ý tử huyệt / pháp lý", "Phụ trách", "Trạng thái"])
    checklist_rows = [
        ("Tầng A - Trước đóng thầu", "Đơn dự thầu (Mẫu 02A) & Thỏa thuận liên danh (Mẫu 03 nếu có)", "Webform", "E-CDNT 10, 11", "Nộp bằng tài khoản CÔNG TY CHÍNH (cấm dùng tài khoản chi nhánh - Điều 27.4 TT 79)", "Đấu thầu", "[ ]"),
        ("Tầng A - Trước đóng thầu", "Bảo đảm dự thầu (Mẫu 04A/04B TT 134 hoặc Bảo lãnh điện tử)", "Scan / Điện tử / Cam kết", "E-BDL 18.2, E-CDNT 18", "Dưới 50tr chỉ cam kết trong đơn (trừ diện phạt x3). Liên danh phải cùng 1 thể thức giấy hoặc điện tử", "Tài chính", "[ ]"),
        ("Tầng A - Trước đóng thầu", "Kê khai Năng lực tài chính (Mẫu 08), Thuế, Lịch sử HĐ (Mẫu 07)", "Webform (Hệ thống tự trích xuất)", "Chương III Mục 2, Điều 27 TT 79", "Số liệu từ 2021 nếu tự sửa phải khớp tuyệt đối Thuế điện tử (sai lệch = gian lận)", "Kế toán", "[ ]"),
        ("Tầng A - Trước đóng thầu", "Hợp đồng tương tự (Mẫu 05A) hoặc Năng lực SX (Mẫu 05B)", "Webform + Scan chứng minh", "Chương III Mục 2", "Đính kèm HĐ + biên bản nghiệm thu/thanh lý + hóa đơn (+ TKHQ nếu cần)", "Đấu thầu", "[ ]"),
        ("Tầng A - Trước đóng thầu", "Cam kết / HĐ nguyên tắc bảo hành, bảo trì, cung cấp vật tư thay thế", "Scan đính kèm", "Bảng 01 Mục 5 & Mục 3 C.III", "Kiểm tra số tháng bảo hành, thời gian có mặt sửa chữa, năm cung cấp vật tư thay thế", "Kỹ thuật", "[ ]"),
        ("Tầng A - Trước đóng thầu", "Bảng tiến độ cung cấp (Mẫu 10A)", "Webform", "E-CDNT 11, Mẫu 01A", "Không được đề xuất giao hàng muộn hơn Ngày giao hàng muộn nhất (loại thẳng)", "Kỹ thuật", "[ ]"),
        ("Tầng A - Trước đóng thầu", "Đề xuất về hàng hóa (Mẫu 10B)", "Webform", "E-CDNT 15.5–15.8", "CẤM ghi 'theo đề xuất kỹ thuật'; điền đủ Ký mã hiệu, Nhãn hiệu, Xuất xứ, Hãng SX; không chào 2 hãng cho 1 ĐVT", "Kỹ thuật", "[ ]"),
        ("Tầng A - Trước đóng thầu", "Hồ sơ kỹ thuật: Catalô, HDSD, ISO 13485, Phân loại/Số lưu hành TBYT, Bản dịch TV", "Scan đính kèm (tách Sub-Folder)", "E-CDNT 15.9, Mục 3 C.III, C.V", "Khớp 100% với Mẫu 10B; tách file riêng từng mặt hàng & highlight thông số nếu CĐT yêu cầu", "Kỹ thuật", "[ ]"),
        ("Tầng A - Trước đóng thầu", "Biểu mẫu bổ sung theo E-BDL 10.8 & Chương V (VD: Mẫu 21A–21D, báo giá bảo trì/phụ kiện)", "Excel + Scan", "E-BDL 10.8, Chunk 4", "Rà soát kỹ toàn bộ phần cuối Chương V để không bỏ sót mẫu tự thiết kế của CĐT", "Đấu thầu/KT", "[ ]"),
        ("Tầng A - Trước đóng thầu", "Bảng tổng hợp & chi tiết giá dự thầu (Mẫu 11, 12.1/12.2, 13, 14) + Ưu đãi (Mẫu 15A–C)", "Webform (+ Scan chứng minh ưu đãi)", "E-CDNT 13, 28, E-BDL 13.5", "Giá phải gồm đủ thuế/phí (tại 28 ngày trước đóng thầu) và chi phí ẩn (kiểm định, lắp đặt, đào tạo)", "Tài chính", "[ ]"),
        ("Tầng B - Đối chiếu & Ký HĐ", "Bộ bản gốc đối chiếu tài liệu (trong 05 ngày làm việc khi xếp hạng 1)", "Bản gốc trực tiếp", "E-CDNT 30", "Bản gốc bảo lãnh giấy, HĐ tương tự, nghiệm thu, hóa đơn, bằng cấp nhân sự, BCTC/thuế (nếu tự sửa)", "Đấu thầu", "[ ]"),
        ("Tầng B - Đối chiếu & Ký HĐ", "Giấy phép bán hàng / Thư ủy quyền của NSX (nếu E-BDL 16.2 có yêu cầu)", "Xuất trình trước ký HĐ", "E-BDL 16.2", "Không bị loại nếu chưa nộp trong E-HSDT, nhưng bắt buộc có trước khi ký hợp đồng", "Kinh doanh", "[ ]"),
        ("Tầng B - Đối chiếu & Ký HĐ", "Bảo đảm thực hiện hợp đồng (2%–10%) & Chứng từ giao hàng (CO, CQ, TKHQ, kiểm định)", "Trước hiệu lực HĐ / Giao hàng", "Chương VII (E-ĐKCT 5.2, 9)", "Kiểm tra yêu cầu công chứng/dịch thuật CO, CQ, bản gốc kết quả kiểm định an toàn bức xạ", "Tài chính/Log", "[ ]"),
    ]
    for r in checklist_rows:
        ws1.append(list(r))
    style_header(ws1, [24, 42, 22, 24, 52, 15, 12])
    for row in ws1.iter_rows(min_row=2):
        for c in row:
            c.alignment = wrap_top

    # --- Sheet 2: Audit_LamRo_HSMT ---
    ws2 = wb.create_sheet("Audit_LamRo_HSMT")
    ws2.append(["STT", "Mức độ", "Nhóm vấn đề", "Nội dung bất thường / mâu thuẫn", "Bằng chứng trích từ E-HSMT", "Căn cứ pháp lý (Wiki)", "Đề xuất hành động / Câu hỏi làm rõ"])
    for idx, fnd in enumerate(ctx.findings, 1):
        ws2.append([idx, fnd.severity, fnd.category, fnd.title, fnd.evidence, fnd.legal_basis, fnd.action])
    style_header(ws2, [6, 11, 24, 38, 42, 42, 42])
    for row in ws2.iter_rows(min_row=2):
        sev = row[1].value
        fill = high_fill if sev == "HIGH" else (med_fill if sev == "MEDIUM" else info_fill)
        for c in row:
            c.alignment = wrap_top
            c.fill = fill

    # --- Sheet 3: TSKT_SoSanh ---
    ws3 = wb.create_sheet("TSKT_SoSanh")
    ws3.append([
        "STT",
        "Mã phần (lô)",
        "Tên phần (lô)",
        "Nhóm yêu cầu",
        "Nhóm phụ / Bộ phận",
        "Tên thông số",
        "Toán tử",
        "Giá trị / Ngưỡng E-HSMT",
        "Đơn vị",
        "Yêu cầu nguyên văn (E-HSMT)",
        "Nguồn tham chiếu",
        "Đề xuất chào thầu (Model + Giá trị + Trang Catalô)",
        "Đánh giá (Đạt/Chấp nhận/KĐ) & Ghi chú",
    ])
    for idx, sr in enumerate(ctx.spec_rows, 1):
        ws3.append([
            idx,
            sr.lot_code,
            sr.lot_name,
            sr.group,
            sr.subgroup,
            sr.param_name,
            sr.operator,
            sr.threshold,
            sr.unit,
            sr.raw_text,
            sr.source_ref,
            "",
            "",
        ])
    style_header(ws3, [6, 16, 28, 18, 22, 28, 11, 28, 10, 44, 24, 34, 26])
    for row in ws3.iter_rows(min_row=2):
        for c in row:
            c.alignment = wrap_top

    wb.save(xlsx_path)


# ---------------------------------------------------------------------------
# 6. Main Package Processor
# ---------------------------------------------------------------------------

def process_package(pkg_dir: Path, selected_lots: Optional[List[str]] = None, list_lots_only: bool = False):
    pdfs = sorted(pkg_dir.glob("*.pdf"))
    if not pdfs:
        print(f"⚠️ Không tìm thấy file PDF HSMT trong {pkg_dir}")
        return
    pdf_path = pdfs[0]
    zip_paths = sorted(pkg_dir.glob("*.zip"))
    out_dir = pkg_dir / "_parsed"

    doc = fitz.open(pdf_path)
    meta = parse_cover_metadata(doc)
    sections = detect_pdf_sections(doc)
    lots = extract_lots_from_ebdl(doc, sections["chuong_2_ebdl"]) if "chuong_2_ebdl" in sections else []

    if list_lots_only:
        print(f"\n📦 {pkg_dir.name} | {meta.get('etbmt')} | {len(doc)} trang | Tìm thấy {len(lots)} phần/lô:")
        for idx, lt in enumerate(lots, 1):
            print(f"  {idx:3d}. {lt['code']} | BĐDT: {lt['bid_security_vnd']:>12s} | {lt['name'][:85]}")
        doc.close()
        return

    print(f"\n🚀 Đang xử lý gói: {pkg_dir.name} ({pdf_path.name}, {len(doc)} trang, {len(lots)} phần/lô)...")
    out_dir.mkdir(parents=True, exist_ok=True)
    ctx = PackageContext(
        pkg_dir=pkg_dir,
        out_dir=out_dir,
        pdf_path=pdf_path,
        zip_paths=zip_paths,
        total_pages=len(doc),
        meta=meta,
        sections=sections,
        lots=lots,
        selected_lots=selected_lots or [],
    )

    # Chunk 1: E-BDL
    ebdl_md = ""
    if "chuong_2_ebdl" in sections:
        ebdl_md = extract_pdf_range_markdown(doc, sections["chuong_2_ebdl"], ctx.selected_lots, keep_head_pages=5)
    (out_dir / "01_E_BDL.md").write_text(f"# Chunk 1: Bảng dữ liệu đấu thầu (E-BDL) — {meta.get('etbmt')}\n\n{ebdl_md}\n", encoding="utf-8")

    # Chunk 2: Chương III Mục 2 (Năng lực & Kinh nghiệm)
    nlkn_md = ""
    if "chuong_3_muc_2" in sections:
        nlkn_md = extract_pdf_range_markdown(doc, sections["chuong_3_muc_2"], ctx.selected_lots, keep_head_pages=4)
    (out_dir / "02_NANG_LUC_KINH_NGHIEM.md").write_text(
        f"# Chunk 2: Tiêu chuẩn Năng lực & Kinh nghiệm (Chương III Mục 2) — {meta.get('etbmt')}\n\n{nlkn_md}\n",
        encoding="utf-8",
    )

    # Extract Mẫu 01A/B/D/E & Mẫu 04A (for audit)
    mau01_md = ""
    if "chuong_4_mau_01" in sections:
        mau01_md = extract_pdf_range_markdown(doc, sections["chuong_4_mau_01"], ctx.selected_lots, keep_head_pages=2)
    mau04a_txt = ""
    if "mau_04a" in sections:
        s4, e4 = sections["mau_04a"]
        mau04a_txt = "\n".join(clean_pdf_page_text(doc[p].get_text("text")) for p in range(s4, e4 + 1))

    # Chunk 6: Chương VII E-ĐKCT
    edkct_md = ""
    if "chuong_7_edkct" in sections:
        edkct_md = extract_pdf_range_markdown(doc, sections["chuong_7_edkct"], None)
    (out_dir / "06_E_DKCT_HOP_DONG.md").write_text(
        f"# Chunk 6: Điều kiện cụ thể của hợp đồng (E-ĐKCT) — {meta.get('etbmt')}\n\n{edkct_md}\n",
        encoding="utf-8",
    )
    doc.close()

    # Extract attachments (.zip + nested .rar)
    ctx.extracted_files = extract_attachments(pkg_dir, out_dir / "attachments_extracted")

    muc34_parts = []
    c5_general_parts = []
    c5_tskt_parts = []

    for f in ctx.extracted_files:
        role = classify_attachment(f)
        if role == "muc_3_4":
            muc34_parts.append(read_attachment_as_markdown(f))
        else:
            if f.suffix.lower() == ".docx":
                g_md, t_md, rows = split_chuong_5_docx(f, ctx.selected_lots)
                c5_general_parts.append(g_md)
                c5_tskt_parts.append(t_md)
                ctx.spec_rows.extend(rows)
            elif f.suffix.lower() == ".pdf":
                g_md, t_md, rows = extract_specs_from_chuong_5_pdf(f, ctx.selected_lots)
                c5_general_parts.append(g_md)
                c5_tskt_parts.append(t_md)
                ctx.spec_rows.extend(rows)
            else:
                c5_general_parts.append(read_attachment_as_markdown(f))

    muc34_md = "\n\n---\n\n".join(muc34_parts)
    c5_gen_md = "\n\n---\n\n".join(c5_general_parts)
    c5_tskt_md = "\n\n---\n\n".join(c5_tskt_parts)

    # Chunk 3: Phạm vi cung cấp (Mẫu 01A/B/D/E) + Mục 3 & 4 Chương III
    (out_dir / "03_PHAM_VI_VA_TIEU_CHUAN.md").write_text(
        f"# Chunk 3: Phạm vi cung cấp (Mẫu 01) & Tiêu chuẩn Kỹ thuật/Tài chính (Mục 3–4 Chương III)\n\n"
        f"## A. Phạm vi cung cấp từ PDF e-GP (Mẫu 01A/01B/01D/01E)\n\n{mau01_md}\n\n---\n\n"
        f"## B. Tiêu chuẩn đánh giá từ File đính kèm (Mục 3 & Mục 4 Chương III)\n\n{muc34_md}\n",
        encoding="utf-8",
    )

    # Chunk 4: Chương V Yêu cầu chung & Biểu mẫu bổ sung
    (out_dir / "04_CHUONG_V_YEU_CAU_CHUNG.md").write_text(
        f"# Chunk 4: Chương V — Yêu cầu chung & Biểu mẫu bổ sung của Chủ đầu tư\n\n{c5_gen_md}\n",
        encoding="utf-8",
    )

    # Chunk 5: Chương V TSKT chi tiết
    (out_dir / "05_CHUONG_V_TSKT_CHI_TIET.md").write_text(
        f"# Chunk 5: Chương V — Thông số kỹ thuật chi tiết ({len(ctx.spec_rows)} dòng nguyên tử)\n\n{c5_tskt_md}\n",
        encoding="utf-8",
    )

    # Run automated legal audit
    ctx.findings = run_automated_audit(
        ctx, ebdl_md, mau01_md, mau04a_txt, muc34_md, c5_gen_md, c5_tskt_md, edkct_md
    )

    # Write 00_OVERVIEW_AND_AUDIT.md
    sec_rows = "\n".join(
        f"| `{k}` | Trang {v[0] + 1} – {v[1] + 1} ({v[1] - v[0] + 1} tr) |"
        for k, v in sections.items()
    )
    att_rows = "\n".join(f"- `{f.relative_to(out_dir).as_posix()}` ({f.stat().st_size / 1024:.1f} KB)" for f in ctx.extracted_files)
    audit_blocks = []
    for i, fd in enumerate(ctx.findings, 1):
        audit_blocks.append(
            f"### {i}. [{fd.severity}] {fd.title}\n"
            f"- **Nhóm:** {fd.category}\n"
            f"- **Bằng chứng:** {fd.evidence}\n"
            f"- **Căn cứ pháp lý:** {fd.legal_basis}\n"
            f"- **Đề xuất xử lý:** {fd.action}"
        )

    overview_md = f"""# Tổng Quan & Kiểm Toán Tự Động E-HSMT — {meta.get('etbmt') or pkg_dir.name}

## 1. Thông tin gói thầu (Trang 1 PDF e-GP)
- **Số E-TBMT:** `{meta.get('etbmt', '')}`
- **Tên gói thầu:** {meta.get('ten_goi_thau', '')}
- **Dự án / Dự toán mua sắm:** {meta.get('du_an', '')}
- **Ngày phát hành:** {meta.get('ngay_phat_hanh', '')} | **Quyết định phê duyệt:** {meta.get('quyet_dinh', '')}
- **Tổng số trang PDF gốc:** {ctx.total_pages} trang | **Tổng số phần/lô nhận diện:** {len(lots)} phần/lô
- **Bộ lọc phần/lô đang áp dụng:** {', '.join(ctx.selected_lots) if ctx.selected_lots else 'Toàn bộ gói thầu'}
- **Số dòng thông số kỹ thuật nguyên tử bóc tách được:** {len(ctx.spec_rows)} dòng (xem `TSKT_SO_SANH.xlsx`)

## 2. Bản đồ các phần biến đổi đã tách từ PDF gốc
| Thành phần | Phạm vi trang |
| :--- | :--- |
{sec_rows}

## 3. Tệp đính kèm đã giải nén từ ZIP/RAR
{att_rows if att_rows else '- *(Không có tệp đính kèm)*'}

## 4. Kết quả Kiểm toán Tự động (Điểm mâu thuẫn / bất thường cần làm rõ)

> **Lưu ý mốc thời gian bắt buộc:** Gửi yêu cầu làm rõ E-HSMT hoặc đơn kiến nghị về E-HSMT trên e-GP **chậm nhất 03 ngày làm việc trước ngày đóng thầu** (E-CDNT 7.2, Điều 18.3 TT 79 & Điều 15 NĐ 349/2026).

{chr(10).join(audit_blocks) if audit_blocks else '*(Chưa phát hiện cảnh báo tự động — vẫn cần đọc thủ công 6 Chunk theo hướng dẫn).*'}
"""
    (out_dir / "00_OVERVIEW_AND_AUDIT.md").write_text(overview_md, encoding="utf-8")

    # Write Excel workbook
    xlsx_path = out_dir / "TSKT_SO_SANH.xlsx"
    write_excel_workbook(ctx, xlsx_path)

    print(f"  ✅ Hoàn tất! Xuất 7 tệp .md + {xlsx_path.name} tại: {out_dir}")
    print(f"     - Cảnh báo kiểm toán tự động: {len(ctx.findings)} mục")
    print(f"     - Dòng TSKT nguyên tử bóc tách: {len(ctx.spec_rows)} dòng")


def main():
    parser = argparse.ArgumentParser(description="Chia nhỏ & chuẩn hóa E-HSMT Hàng hóa 1GĐ1T từ e-GP")
    parser.add_argument("target", help="Đường dẫn thư mục 1 gói thầu (hoặc thư mục cha khi dùng --all)")
    parser.add_argument("--lots", default="", help="Danh sách Mã phần (lô) muốn lọc, phân cách bằng dấu phẩy (VD: PP2600481358,PP2600481359)")
    parser.add_argument("--list-lots", action="store_true", help="Chỉ quét và in danh sách Mã phần (lô) của gói thầu")
    parser.add_argument("--all", action="store_true", help="Chạy trên tất cả thư mục con chứa gói thầu trong thư mục target")
    args = parser.parse_args()

    target = Path(args.target).resolve()
    if not target.exists():
        print(f"❌ Không tìm thấy đường dẫn: {target}")
        sys.exit(1)

    selected_lots = [x.strip() for x in args.lots.split(",") if x.strip()] if args.lots else []

    if args.all:
        pkg_dirs = [d for d in sorted(target.iterdir()) if d.is_dir() and list(d.glob("*.pdf"))]
        for d in pkg_dirs:
            process_package(d, selected_lots=selected_lots, list_lots_only=args.list_lots)
    else:
        process_package(target, selected_lots=selected_lots, list_lots_only=args.list_lots)


if __name__ == "__main__":
    main()
