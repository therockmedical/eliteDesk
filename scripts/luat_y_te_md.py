"""Dựng markdown tra cứu từ lớp chữ PDF văn bản pháp luật y tế (hạng mục 0.8).

Đầu vào: `references/luat-y-te/*.txt` (lớp chữ trích từ PDF chính thức, xem `nguon.json`).
Đầu ra: `references/luat-y-te/*.md` cùng định dạng file nguyên văn của law-wiki (tiêu đề `### Điều N.`, dấu chú
thích `[[n]](#footnote-n)`, danh sách chú thích cuối file) để `bid_core.law.corpus` tách Điều như văn bản khác.

Chạy: python scripts/luat_y_te_md.py   (tất định; chạy lại khi thay file .txt)

Xử lý bản hợp nhất (VBHN) PDF:
- Mỗi trang: thân → dòng " " → chú thích cuối trang → dòng số trang. Chú thích cắt khỏi thân.
- Số chú thích dính vào chữ ("thiết bị y tế72") hoặc đứng đầu dòng sau: bỏ theo đúng thứ tự số trên trang.
- Chú thích "Cụm từ “trang thiết bị y tế” được sửa đổi bởi cụm từ “thiết bị y tế”…" (lặp hàng trăm lần) bỏ hẳn;
  chú thích khác (Điều/khoản được sửa đổi, bổ sung, bãi bỏ bởi văn bản nào) giữ lại.
- Dòng bị ngắt do khổ giấy được nối lại; đoạn mới bắt đầu ở Chương/Mục/Điều/khoản/điểm.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
THU_MUC = ROOT / "references" / "luat-y-te"

_SO_TRANG = re.compile(r"^\d{1,3}$")
_CHU_THICH = re.compile(r"^(\d{1,4}) (\S.*)$")
_CUM_TU = re.compile(r"^Cụm từ “trang thiết bị y tế” được sửa đổi bởi cụm từ “thiết bị y tế”")
_DAU_DOAN = re.compile(r"^(Điều \d+[a-zđ]?\.|Chương [IVXLC]+\b|Mục \d+\b|MỤC \d+\b|\d+[a-zđ]?\.(\s|$)|[a-zđ]\)(\s|$)|"
                       r"Nơi nhận|[A-ZĐ][A-ZĐÀ-Ỹ ,]{6,}$)")
_CONG_BAO = re.compile(r"^(CÔNG BÁO/Số [^/]+/Ngày \S+ \d+|\d+ CÔNG BÁO/Số [^/]+/Ngày \S+)\s*$")


def _tach_trang(lines: list[str]) -> tuple[list[list[str]], list[list[int]], dict[int, str]]:
    """Trả (thân từng trang, số chú thích của từng trang, {số chú thích: nội dung})."""
    trang: list[list[str]] = [[]]
    so_trang: list[list[int]] = [[]]
    notes: dict[int, str] = {}
    trong_chu_thich = False
    cuoi: int | None = None
    for ln in lines:
        st = ln.rstrip()
        if not trong_chu_thich:
            if st.strip() == "":
                trong_chu_thich = True
                continue
            if _SO_TRANG.match(st.strip()) and trang[-1] == []:
                continue  # số trang ở đầu trang (trang không có chú thích)
            trang[-1].append(st)
            continue
        if _SO_TRANG.match(st.strip()):
            trong_chu_thich = False
            trang.append([])
            so_trang.append([])
            continue
        m = _CHU_THICH.match(st.strip())
        if m and (cuoi is None or int(m.group(1)) == cuoi + 1):
            cuoi = int(m.group(1))
            notes[cuoi] = m.group(2).strip()
            so_trang[-1].append(cuoi)
        elif cuoi is not None:
            notes[cuoi] += " " + st.strip()
    return trang, so_trang, notes


def _bo_so_chu_thich(than: str, so: list[int], giu: set[int]) -> tuple[str, list[int]]:
    """Bỏ (hoặc thay bằng dấu chú thích law-wiki) các số chú thích theo đúng thứ tự trên trang."""
    pos, khong_thay = 0, []
    for j, n in enumerate(so):
        sau = rf"(?!\d)|(?={so[j + 1]}(?!\d))" if j + 1 < len(so) else r"(?!\d)"
        pat = re.compile(rf"(?m)(?<=[^\d\s]){n}(?:{sau})|^{n}(?=[ ;,:.)]|$)|(?<=\s){n}(?=[^\W\d_])|(?<= ){n}$|(?<=^Mục \d){n}$")
        m = pat.search(than, pos)
        if not m:
            khong_thay.append(n)
            continue
        thay = f"[[{n}]](#footnote-{n})" if n in giu else ""
        than = than[:m.start()] + thay + than[m.end():]
        pos = m.start() + len(thay)
    return than, khong_thay


_KY = re.compile(r"^(BỘ Y TẾ _+ Số:|CHỦ TỊCH QUỐC HỘI)")


def _bo_phan_ky(doan: list[str]) -> list[str]:
    """Bỏ phần chữ ký, xác thực, nơi nhận sau Điều cuối."""
    for i, s in enumerate(doan):
        if _KY.match(s):
            return doan[:i]
    return doan


def _noi_dong(lines: list[str]) -> list[str]:
    out: list[str] = []
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        dieu_xong = bool(out) and out[-1].startswith("Điều ") and not s[:1].islower()
        if out and not _DAU_DOAN.match(s) and not dieu_xong:
            out[-1] = (out[-1] + " " + s) if not out[-1].endswith("-") else out[-1] + s
        else:
            out.append(s)
    return out


def vbhn_sang_md(text: str) -> tuple[str, list[int]]:
    trang, so_trang, notes = _tach_trang(text.splitlines())
    giu = {n for n, t in notes.items() if not _CUM_TU.match(t)}
    body_lines: list[str] = []
    khong_thay: list[int] = []
    for than, nums in zip(trang, so_trang):
        joined, kt = _bo_so_chu_thich("\n".join(than), nums, giu)
        khong_thay += kt
        body_lines += joined.splitlines()
    body_lines = [re.sub(r"^(\d+[a-zđ]?\.)(?=\[\[)", r"\1 ", x) for x in body_lines]
    doan = _bo_phan_ky(_noi_dong(body_lines))
    md = []
    for s in doan:
        md.append(f"### {s}" if re.match(r"^Điều \d+[a-zđ]?\.", s) else s)
        md.append("")
    md.append("---")
    md.append("")
    for n in sorted(giu):
        md.append(f"{n}. {notes[n]} [↑](#footnote-ref-{n})")
    return "\n".join(md) + "\n", khong_thay


def cong_bao_sang_md(text: str) -> str:
    lines = [ln for ln in text.splitlines() if ln.strip() and not _CONG_BAO.match(ln.strip())]
    md = []
    for s in _bo_phan_ky(_noi_dong(lines)):
        md.append(f"### {s}" if re.match(r"^Điều \d+[a-zđ]?\.", s) else s)
        md.append("")
    return "\n".join(md)


def main() -> int:
    vbhn = (THU_MUC / "08-vbhn-byt-2026.txt").read_text(encoding="utf-8")
    md, sot = vbhn_sang_md(vbhn)
    (THU_MUC / "nd-98-2021-vbhn-08-2026.md").write_text(md, encoding="utf-8")
    if sot:
        print(f"Cảnh báo: {len(sot)} số chú thích không tìm thấy trong thân: {sot[:20]}", file=sys.stderr)
    luat = (THU_MUC / "luat-91-2025-qh15.txt").read_text(encoding="utf-8")
    (THU_MUC / "luat-91-2025.md").write_text(cong_bao_sang_md(luat), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
