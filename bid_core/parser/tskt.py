"""Tách thông số kỹ thuật Chương V thành dòng nguyên tử (nền cho bảng TSKT_SoSanh, hạng mục 1.6/1.8).

Chuyển từ `split_chuong_5_docx` / `extract_specs_from_chuong_5_pdf` của script gốc, với các sửa lỗi
nhận nhầm dòng tiêu đề thành thông số:

1. Mỗi đoạn trong ô là một dòng (script gốc nối cả ô thành một dòng, trộn tiêu đề với thông số).
2. Dòng gạch đầu dòng kết thúc bằng ":" mà không có giá trị ("- Bộ chuẩn trực:") là bộ phận, không
   phải thông số.
3. Hàng gộp ngang (mọi ô cùng nội dung) và hàng lặp tiêu đề bảng (STT | Nội dung...) không là thông số.
4. Tiêu đề đánh số ("1. Máy chính", "II. YÊU CẦU KỸ THUẬT", "2.3 Tấm nhận ảnh") là nhóm/bộ phận dù
   có chữ số.
5. "Phần 1: ..." / "Lô 2 - ..." là tiêu đề phần (lô), kể cả khi không có mã PP.
6. Dòng có dạng "tên: giá trị" (kể cả không gạch đầu dòng, ví dụ "Thiết bị X Quang di động: kỹ thuật
   số") là thông số, không bị coi là bộ phận chỉ vì ngắn.

Toán tử dùng enum `toan_tu` của schema v0.2. Đây là bản tất định để kiểm độ phủ; dòng chính thức do
bước trích (1.2/1.6) tạo, có `block_id + quote`.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

from .egp import LOT_CODE_RE
from .models import Block, ParsedDocument

_BULLET_RE = re.compile(r"^[\-\+\*•·●▪◦–—'’]+\s*")
_NUM_HEAD_RE = re.compile(r"^(?:\d{1,2}(?:\.\d{1,2}){0,3}\.?|[IVXLC]{1,6}\.|[A-ZĐ]\.|[a-zđ]\))\s+(?P<rest>\S.*)$")
_LOT_HEAD_RE = re.compile(r"^(?:Phần|Lô|PHẦN|LÔ)\s*(?:số\s*)?(?P<n>\d{1,3})\b\s*[:\.\-–—]?\s*(?P<name>.*)$")
_OP_RE = re.compile(r"≥|≤|>=|<=|>|<|±")
_GROUP_KEYS = (
    ("cau_hinh", re.compile(r"cấu hình", re.IGNORECASE)),
    ("dich_vu_bao_hanh", re.compile(r"bảo hành|bảo trì|dịch vụ|yêu cầu khác|các yêu cầu khác|giao hàng|đào tạo", re.IGNORECASE)),
    ("ky_thuat", re.compile(r"kỹ thuật|thông số|tính năng|đặc tính", re.IGNORECASE)),
    ("yeu_cau_chung", re.compile(r"chung", re.IGNORECASE)),
)
_GROUP_HEAD_RE = re.compile(
    r"^(?:các\s+)?(?:yêu cầu|thông số|đặc tính|tính năng|cấu hình|dịch vụ|điều kiện)\b[^:]{0,70}:?$", re.IGNORECASE
)
# Hàng tiêu đề bảng: có ít nhất một ô "nhãn cột" (STT, Nội dung...) và tổng ≥ 2 nhãn cột
_TABLE_HEADER_STRONG = ("stt", "nội dung", "mã phần", "tên hàng hóa", "tên thiết bị", "danh mục", "số lượng", "đơn vị tính")
_TABLE_HEADER_KEYS = _TABLE_HEADER_STRONG + ("yêu cầu kỹ thuật", "thông số kỹ thuật", "ghi chú", "đơn vị")
_CUSTOM_FORM_KEYS = (
    "tên nhà thầu", "tên và số ký hiệu hợp đồng", "đặc tính kỹ thuật trong e-hsdt", "nội dung e-hsdt",
    "người cam kết",
)
_SPEC_TABLE_KEYS = ("mã phần", "thông số", "yêu cầu cấu hình", "tính năng", "đặc tính kỹ thuật", "yêu cầu kỹ thuật")

UNIT_RE = re.compile(
    r"(?<![A-Za-zÀ-ỹ])("
    r"kW|MW|kVA|VA|kV|mV|V|mAs|mA|A|kHz|MHz|GHz|Hz|mmHg|cmH2O|mm|cm|µm|um|nm|m|kg|g|mg|ml|mL|L|lít"
    r"|°C|độ C|%|W|dB|inchs|inches|inch|bit|pixels|pixel|px|fps|dpi|Mbps|Gbps|GB|TB|MB"
    r"|nhịp/phút|lần/phút|mm/giây|mm/s|tháng|năm|ngày|giờ|phút|giây|bộ|cái|tấm|chiếc|hộp|test|lọ|chai|cuộn"
    r")(?![A-Za-zÀ-ỹ0-9])"
)
_UNIT_CANON = {"inchs": "inch", "inches": "inch", "độ C": "°C", "pixels": "pixel", "um": "µm", "lít": "L"}


@dataclass
class SpecRow:
    lot_code: str
    lot_name: str
    nhom_yc: str  # yeu_cau_chung | cau_hinh | ky_thuat | dich_vu_bao_hanh
    nhom_nhan: str  # nhãn nhóm nguyên văn
    bo_phan: str
    tham_so: str
    toan_tu: str
    gia_tri: str
    don_vi: str
    nguyen_van: str
    block_id: str
    nguon: str

    def to_dict(self) -> dict:
        return asdict(self)


def _strip_bullet(s: str) -> str:
    return _BULLET_RE.sub("", s).strip()


def _letters_upper(s: str) -> bool:
    letters = [c for c in s if c.isalpha()]
    return len(letters) >= 4 and all(c.isupper() for c in letters)


def group_of(label: str) -> str:
    for key, pat in _GROUP_KEYS:
        if pat.search(label):
            return key
    return "ky_thuat"


def classify_line(text: str) -> tuple[str, str]:
    """Phân loại một dòng Chương V → (loại, nhãn).

    loại: `lo` (tiêu đề phần/lô) | `nhom` (nhóm yêu cầu) | `bo_phan` (nhóm phụ) | `thong_so`.
    """
    s = text.strip()
    if LOT_CODE_RE.search(s):
        return "lo", s
    m = _LOT_HEAD_RE.match(s)
    if m and not _OP_RE.search(s):
        return "lo", s
    core = _strip_bullet(s)
    has_bullet = core != s
    mh = _NUM_HEAD_RE.match(core)
    head_core = mh.group("rest") if mh else core
    _left, sep, right = head_core.partition(":")
    has_value = bool(sep) and bool(right.strip())
    if has_value or _OP_RE.search(head_core):
        return "thong_so", s
    label = head_core.rstrip(":.").strip()
    if not label:
        return "thong_so", s
    # Nhóm yêu cầu: viết hoa toàn bộ, hoặc cụm "Yêu cầu .../Thông số kỹ thuật..." không có giá trị
    if not has_bullet and len(label) < 90 and (_letters_upper(label) or _GROUP_HEAD_RE.match(label)):
        return "nhom", label
    # Bộ phận: kết thúc bằng ":" (kể cả có gạch đầu dòng), hoặc tiêu đề đánh số, hoặc dòng ngắn
    # không gạch đầu dòng, không số
    if sep and not has_value:
        return "bo_phan", label
    if mh and not has_bullet and len(label) < 90:
        return "bo_phan", label
    if not has_bullet and len(label) < 55 and not re.search(r"\d|%", label):
        return "bo_phan", label
    return "thong_so", s


def parse_operator_and_value(text: str) -> tuple[str, str, str, str]:
    """(tên thông số, toán tử, giá trị nguyên văn, đơn vị)."""
    clean = _strip_bullet(text)
    if ":" in clean:
        left, right = clean.split(":", 1)
        name, val = left.strip(), right.strip()
    else:
        m = _OP_RE.search(clean)
        if m:
            name, val = clean[: m.start()].strip(), clean[m.start():].strip()
        else:
            name, val = clean[:80], clean
    whole = f"{name} {val}"
    has_ge = bool(re.search(r"≥|>=", val))
    has_le = bool(re.search(r"≤|<=", val))
    num = r"\d+(?:[\.,]\d+)?"
    if has_ge and has_le:
        op = "bao_phu" if re.search(r"≤.*?(đến|tới|-|–|~).*?≥", val) else "trong_khoang"
    elif re.search(rf"(?:từ\s*)?{num}\s*\S{{0,6}}\s*(?:-|–|~|đến|tới)\s*{num}", val, re.IGNORECASE) and not re.search(
        r"\d+\s*/\s*\d+", val
    ):
        op = "bao_phu" if re.search(r"dải|khoảng đo|phạm vi", name, re.IGNORECASE) else "trong_khoang"
    elif has_ge or re.search(r"tối thiểu|không nhỏ hơn|không ít hơn|ít nhất|trở lên", whole, re.IGNORECASE):
        op = ">="
    elif has_le or re.search(r"không quá|không lớn hơn|không vượt quá|trở xuống", whole, re.IGNORECASE) or re.search(
        r"tối đa", val, re.IGNORECASE
    ):
        op = "<="
    elif ">" in val:
        op = ">"
    elif "<" in val:
        op = "<"
    elif re.search(r"\d", val):
        op = "="
    else:
        op = "co"
    mu = UNIT_RE.search(val)
    unit = _UNIT_CANON.get(mu.group(1), mu.group(1)) if mu else ""
    return name, op, val, unit


class _State:
    def __init__(self, default_lot: str, lots: list[dict[str, str]]):
        self.lots = lots
        self.lot_code = "CHUNG"
        self.lot_name = default_lot
        self.group = "ky_thuat"
        self.group_label = "Yêu cầu kỹ thuật"
        self.bo_phan = ""

    def set_lot(self, text: str) -> None:
        m = LOT_CODE_RE.search(text)
        if m:
            self.lot_code = m.group(0)
        else:
            mm = _LOT_HEAD_RE.match(text.strip())
            n = int(mm.group("n")) if mm else 0
            self.lot_code = self.lots[n - 1]["code"] if 0 < n <= len(self.lots) else f"Phần {n}"
        self.lot_name = text
        self.group, self.group_label, self.bo_phan = "yeu_cau_chung", "Yêu cầu chung", ""

    def set_group(self, label: str) -> None:
        self.group, self.group_label, self.bo_phan = group_of(label), label, ""


def _is_table_header_row(texts: list[str]) -> bool:
    joined = " | ".join(t.lower() for t in texts if t)
    if not joined:
        return False
    cells = [t.lower().strip() for t in texts if t]
    strong = any(c == k or c.startswith(k + " ") for c in cells for k in _TABLE_HEADER_STRONG)
    hits = sum(1 for k in _TABLE_HEADER_KEYS if k in joined)
    return strong and hits >= 2 and not _OP_RE.search(joined) and len(joined) < 200


def _tables(doc: ParsedDocument) -> dict[int, dict[int, dict[int, list[Block]]]]:
    tables: dict[int, dict[int, dict[int, list[Block]]]] = {}
    for b in doc.blocks:
        if b.bang is None:
            continue
        tables.setdefault(b.bang, {}).setdefault(b.hang, {}).setdefault(b.cot, []).append(b)
    return tables


def spec_table_ids(doc: ParsedDocument) -> set[int]:
    """Bảng nào là bảng thông số (heuristic như script gốc)."""
    ids = set()
    for ti, rows in _tables(doc).items():
        first = rows[min(rows)]
        header = " ".join(b.van_ban.lower() for cells in first.values() for b in cells)
        ncols = max((max(r) for r in rows.values()), default=1)
        if any(k in header for k in _CUSTOM_FORM_KEYS):
            continue
        if (ncols == 2 and len(rows) >= 10) or any(k in header for k in _SPEC_TABLE_KEYS):
            ids.add(ti)
    return ids


def _emit(st: _State, b: Block, text: str, doc: ParsedDocument, out: list[SpecRow], selected: list[str]) -> None:
    kind, label = classify_line(text)
    if kind == "lo":
        st.set_lot(label)
        return
    if selected and st.lot_code != "CHUNG" and st.lot_code not in selected:
        return
    if kind == "nhom":
        st.set_group(label)
        return
    if kind == "bo_phan":
        st.bo_phan = label
        return
    name, op, val, unit = parse_operator_and_value(text)
    where = f"bảng {b.bang}, hàng {b.hang}" if b.bang is not None else (f"trang {b.trang}" if b.trang else "")
    out.append(
        SpecRow(
            lot_code=st.lot_code,
            lot_name=st.lot_name,
            nhom_yc=st.group,
            nhom_nhan=st.group_label,
            bo_phan=st.bo_phan,
            tham_so=name,
            toan_tu=op,
            gia_tri=val,
            don_vi=unit,
            nguyen_van=text,
            block_id=b.block_id,
            nguon=f"{doc.ten_file} | {where}".rstrip(" |"),
        )
    )


def extract_spec_rows(
    doc: ParsedDocument, lots: list[dict[str, str]] | None = None, selected_lots: list[str] | None = None
) -> list[SpecRow]:
    lots = lots or []
    selected = selected_lots or []
    out: list[SpecRow] = []
    if doc.dinh_dang == "pdf":
        st = _State(doc.ten_file, lots)
        for b in doc.blocks:
            _emit(st, b, b.van_ban, doc, out, selected)
        return out

    tables = _tables(doc)
    for ti in sorted(spec_table_ids(doc)):
        st = _State(doc.ten_file, lots)
        rows = tables[ti]
        ncols = max(max(r) for r in rows.values())
        for ri in sorted(rows):
            cells = rows[ri]
            texts = [" ".join(b.van_ban for b in cells[c]) for c in sorted(cells)]
            first_block = next(iter(cells[min(cells)]))
            if first_block.hang_tieu_de or _is_table_header_row(texts):
                continue
            nonempty = [t for t in texts if t]
            # Hàng gộp ngang / chỉ một ô có chữ trải cả hàng: tiêu đề (phần, nhóm, bộ phận)
            merged = len(set(nonempty)) == 1 and (len(nonempty) > 1 or (len(cells) == 1 and ncols > 1))
            if merged:
                for b in cells[min(cells)]:
                    kind, label = classify_line(b.van_ban)
                    if kind == "lo":
                        st.set_lot(label)
                    elif kind == "thong_so":
                        _emit(st, b, b.van_ban, doc, out, selected)
                    elif kind == "nhom" or _letters_upper(label):
                        st.set_group(label)
                    else:
                        st.bo_phan = label
                continue
            # Cột 1 có mã PP / "Phần n" → tiêu đề phần
            col1_text = texts[0] if min(cells) == 1 else ""
            if col1_text and classify_line(col1_text)[0] == "lo":
                rest = " ".join(texts[1:]).strip()
                st.set_lot(f"{col1_text} {rest}".strip())
                if rest:
                    st.lot_name = rest
                continue
            body_cols = [c for c in sorted(cells) if c != 1] if ncols >= 2 else sorted(cells)
            if ncols == 2:
                for c in body_cols:
                    for b in cells[c]:
                        _emit(st, b, b.van_ban, doc, out, selected)
            else:
                body = [b for c in body_cols for b in cells[c]]
                if not body:
                    continue
                if len(body_cols) == 1:
                    for b in body:
                        _emit(st, b, b.van_ban, doc, out, selected)
                else:
                    _emit(st, body[0], " | ".join(b.van_ban for b in body), doc, out, selected)
    return out
