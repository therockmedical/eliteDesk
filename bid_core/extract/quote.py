"""Kiểm `quote` bằng code (hạng mục 1.3): chuẩn hóa, khớp chính xác hoặc khớp mờ ≥ 0,95, trả offset.

`quote` có thể kéo sang vài khối liền sau trong cùng tài liệu (PDF ngắt dòng, ô bảng DOCX): khi đó
trả thêm `block_id_cuoi`. Khớp mờ chỉ tha sai khác về chữ, dấu câu: mọi con số trong quote phải có đúng trong đoạn
khớp ("12 inch" không khớp "15 inch"). Không khớp thì tìm thử trong cả tài liệu để gợi ý khối đúng, nhưng dòng vẫn
`khong_khop` (bắt buộc `needs_review`).
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher

NGUONG_KHOP_MO = 0.95
SO_KHOI_NOI_TIEP = 4  # quote được kéo tối đa sang 4 khối liền sau

KHOP = "khop"
KHOP_MO = "khop_mo"
KHONG_KHOP = "khong_khop"

_TRANS = str.maketrans({
    "“": '"', "”": '"', "„": '"', "‘": "'", "’": "'", "–": "-", "—": "-", "‑": "-", "−": "-",
    " ": " ", "\u200b": "", "﻿": "", "…": "...",
})


def _ky_tu_nfc(s: str):
    """(vị trí trong chuỗi gốc, ký tự NFC). Chuỗi NFD có dấu tách rời: ký tự ghép lấy vị trí chữ cái gốc."""
    if unicodedata.is_normalized("NFC", s):
        return enumerate(s)
    return ((m.start(), c) for m in re.finditer(r"(?s).[\u0300-\u036f]*", s) for c in unicodedata.normalize("NFC", m[0]))


def norm_map(s: str) -> tuple[str, list[int]]:
    """Chuỗi chuẩn hóa (NFC, gộp khoảng trắng, chữ thường, ký tự đồng nghĩa) + bản đồ vị trí về chuỗi gốc."""
    out: list[str] = []
    idx: list[int] = []
    prev_space = True
    for i, ch in _ky_tu_nfc(s):
        t = ch.translate(_TRANS)
        for c in t:
            if c.isspace():
                if prev_space:
                    continue
                out.append(" ")
                idx.append(i)
                prev_space = True
            else:
                for c2 in c.lower():
                    out.append(c2)
                    idx.append(i)
                prev_space = False
    if out and out[-1] == " ":
        out.pop()
        idx.pop()
    return "".join(out), idx


def norm(s: str) -> str:
    return norm_map(s)[0]


@dataclass
class KetQuaQuote:
    trang_thai: str
    diem: float
    bat_dau: int | None = None  # offset trong văn bản khối đầu (hoặc chuỗi nối)
    ket_thuc: int | None = None
    block_id_cuoi: str | None = None
    block_id_goi_y: str | None = None

    @property
    def khop(self) -> bool:
        return self.trang_thai in (KHOP, KHOP_MO)

    def to_dict(self) -> dict:
        d = {"trang_thai_quote": self.trang_thai, "diem_khop": round(self.diem, 4)}
        if self.bat_dau is not None:
            d["offset"] = [self.bat_dau, self.ket_thuc]
        if self.block_id_cuoi:
            d["block_id_cuoi"] = self.block_id_cuoi
        if self.block_id_goi_y:
            d["block_id_goi_y"] = self.block_id_goi_y
        return d


def _fuzzy(q: str, t: str) -> tuple[float, int, int]:
    """Điểm tốt nhất của q so với một đoạn liên tục của t (cửa sổ theo ranh giới từ)."""
    if not q or not t:
        return 0.0, 0, 0
    if len(t) <= len(q) * 1.1:
        return SequenceMatcher(None, q, t, autojunk=False).ratio(), 0, len(t)
    starts = [0] + [m.end() for m in re.finditer(r"[ (\[\-:/;,.+]", t)]
    best = (0.0, 0, 0)
    n = len(q)
    for s in starts:
        for size in (n, n - 1, n + 1, n - max(2, n // 20), n + max(2, n // 20)):
            e = min(len(t), s + size)
            sm = SequenceMatcher(None, q, t[s:e], autojunk=False)
            # hai cận trên rẻ hơn ratio(): bỏ cửa sổ không thể hơn điểm đang có, kết quả không đổi
            if sm.real_quick_ratio() > best[0] and sm.quick_ratio() > best[0] and (r := sm.ratio()) > best[0]:
                best = (r, s, e)
        if best[0] == 1.0:
            break
    return best


def _cuoi(text: str, i: int) -> int:
    """Vị trí ngay sau ký tự thứ i, gồm cả các dấu tách rời của nó (chuỗi NFD)."""
    i += 1
    while i < len(text) and unicodedata.combining(text[i]):
        i += 1
    return i


def _du_so(q: str, t: str, s: int, e: int) -> bool:
    """Mọi con số của q có trong t[s:e], sau khi mở đoạn ra trọn từ để không cắt đôi một con số."""
    s, cuoi = t.rfind(" ", 0, s) + 1, t.find(" ", e)
    so = lambda x: Counter(re.findall(r"\d+(?:[.,]\d+)*", x))
    return so(q) <= so(t[s:cuoi if cuoi >= 0 else len(t)])


def match_text(quote: str, text: str) -> tuple[str, float, int | None, int | None]:
    """So `quote` với một văn bản. Trả (trạng thái, điểm, offset đầu, offset cuối) theo văn bản gốc."""
    q = norm(quote)
    t, idx = norm_map(text)
    if not q:
        return KHONG_KHOP, 0.0, None, None
    pos = t.find(q)
    if pos >= 0:
        return KHOP, 1.0, idx[pos], _cuoi(text, idx[pos + len(q) - 1])
    score, s, e = _fuzzy(q, t)
    if score >= NGUONG_KHOP_MO and e > s and _du_so(q, t, s, e):
        return KHOP_MO, score, idx[s], _cuoi(text, idx[e - 1])
    return KHONG_KHOP, score, None, None


def verify_quote(quote: str, block_id: str, doc_blocks: list, pos: dict[str, int]) -> KetQuaQuote:
    """Kiểm `quote` tại `block_id`. `doc_blocks` là danh sách khối của tài liệu chứa khối đó (theo thứ tự),
    `pos` ánh xạ block_id → chỉ số trong `doc_blocks`."""
    i = pos.get(block_id)
    if i is None:
        return KetQuaQuote(KHONG_KHOP, 0.0)
    best = KetQuaQuote(KHONG_KHOP, 0.0)
    joined = ""
    het: list[int] = []  # vị trí kết thúc của từng khối trong chuỗi nối
    for k in range(SO_KHOI_NOI_TIEP + 1):
        if i + k >= len(doc_blocks):
            break
        joined = doc_blocks[i].van_ban if k == 0 else joined + " " + doc_blocks[i + k].van_ban
        het.append(len(joined))
        st, sc, a, b = match_text(quote, joined)
        if st != KHONG_KHOP and k and (a or 0) >= len(doc_blocks[i].van_ban):
            st = KHONG_KHOP  # quote phải bắt đầu trong khối block_id, chỉ được kéo sang khối sau
        if st != KHONG_KHOP:
            # khớp trọn trong khối đầu thì không ghi block_id_cuoi
            j = next(n for n, h in enumerate(het) if (b or 0) <= h)
            cuoi = doc_blocks[i + j].block_id if j else None
            res = KetQuaQuote(st, sc, a, b, cuoi)
            if st == KHOP:
                return res
            if sc > best.diem:
                best = res
        elif sc > best.diem and best.trang_thai == KHONG_KHOP:
            best = KetQuaQuote(KHONG_KHOP, sc)
        if len(joined) > len(quote) * 3 + 200:
            break
    if best.khop:
        return best
    # gợi ý: quote có nguyên văn ở khối khác của cùng tài liệu
    q = norm(quote)
    for b in doc_blocks:
        if q and q in norm(b.van_ban):
            best.block_id_goi_y = b.block_id
            break
    return best
