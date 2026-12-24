"""Nhận E-HSMT vừa tải từ muasamcong vào kho `HSMT-HSDT/<IB>/` (nền cho hạng mục 0.11 / 1.15).

Mô hình (theo skill `tai-hsmt` của người dùng, đã kiểm chứng 01/12/2026):
- Việc tải làm trên trình duyệt thật của người dùng: người dùng tự đăng nhập (kể cả 2FA), agent chỉ bấm
  "Tải TBMT" → "Tải về" (PDF E-HSMT do hệ thống sinh) và "Xuất Excel" (bảng phạm vi cung cấp).
  Không gọi VNeGP Client Agent, không gọi API, không lưu mật khẩu/token/cookie.
- Module này chỉ làm phần tất định sau khi tải: tìm file, kiểm định dạng, kiểm PDF đúng mã IB,
  tính sha256, chép vào `HSMT-HSDT/<IB>/` và ghi `manifest.json` (URL nguồn + thời điểm tải, spec 3.4.1.2).

Khác với script gốc: không lấy "file mới nhất" mù quáng (PDF phải chứa đúng mã IB ở trang đầu), không
ghi đè im lặng (file khác nội dung được giữ cả hai và gắn cờ), không cần lệnh `file`, nhận cả .xls cũ.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path

from bid_core.parser.document import sha256_file
from bid_core.paths import bid_home

IB_RE = re.compile(r"^IB\d{8,}$")
HSMT_ENV = "BID_HSMT_DIR"
DOWNLOADS_ENV = "BID_DOWNLOADS_DIR"
DEFAULT_MAX_AGE_H = 24
_VN_TZ = timezone(timedelta(hours=7))
_OLE_MAGIC = bytes.fromhex("D0CF11E0A1B11AE1")  # .xls (Excel 97–2003)


@dataclass
class ImportResult:
    ok: bool
    code: str  # ok | invalid_args | no_files | pdf_missing | pdf_wrong_ib | pdf_invalid | needs_review
    ib: str
    message: str = ""
    thu_muc: str = ""
    files: list[dict] = field(default_factory=list)
    canh_bao: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def hsmt_root() -> Path:
    return Path(os.environ.get(HSMT_ENV) or bid_home() / "HSMT-HSDT")


def downloads_dir() -> Path:
    env = os.environ.get(DOWNLOADS_ENV)
    return Path(env) if env else Path.home() / "Downloads"


def pdf_ib(path: Path) -> tuple[bool, str, int]:
    """(là PDF hợp lệ, mã IB tìm thấy ở 2 trang đầu hoặc "", số trang)."""
    with path.open("rb") as f:
        if f.read(5) != b"%PDF-":
            return False, "", 0
    try:
        import pypdfium2 as pdfium

        doc = pdfium.PdfDocument(str(path))
    except pdfium.PdfiumError:
        return False, "", 0
    try:
        n = len(doc)
        text = ""
        for i in range(min(2, n)):
            page = doc[i]
            tp = page.get_textpage()
            text += tp.get_text_range() + "\n"
            tp.close()
            page.close()
    finally:
        doc.close()
    m = re.search(r"IB\d{8,}", re.sub(r"\s+", "", text))
    return True, (m.group(0) if m else ""), n


def excel_kind(path: Path) -> str:
    """'xlsx', 'xls' hoặc '' nếu không phải Excel."""
    with path.open("rb") as f:
        head = f.read(8)
    if head[:2] == b"PK":
        return "xlsx"
    if head == _OLE_MAGIC:
        return "xls"
    return ""


def _candidates(src: Path, exts: set[str], max_age_h: float) -> list[Path]:
    if src.is_file():
        return [src] if src.suffix.lower() in exts else []
    if not src.is_dir():
        return []
    cutoff = time.time() - max_age_h * 3600
    out = [
        p
        for p in src.iterdir()
        if p.is_file() and p.suffix.lower() in exts and not p.name.endswith((".crdownload", ".part"))
        and p.stat().st_mtime >= cutoff
    ]
    return sorted(out, key=lambda p: p.stat().st_mtime, reverse=True)


def _store(src: Path, dest_dir: Path, name: str) -> tuple[Path, str, bool]:
    """Chép src vào dest_dir/name; trùng nội dung thì giữ, khác nội dung thì đặt tên mới. → (đích, sha, đã_có)."""
    sha = sha256_file(src)
    dest = dest_dir / name
    if dest.exists():
        if sha256_file(dest) == sha:
            return dest, sha, True
        stem, suf = dest.stem, dest.suffix
        dest = dest_dir / f"{stem}__{sha[:8]}{suf}"
        if dest.exists():
            return dest, sha, True
    shutil.copy2(src, dest)
    return dest, sha, False


def _now() -> str:
    return datetime.now(_VN_TZ).isoformat(timespec="seconds")


def hsmt_import(
    ib: str,
    src: str | Path | None = None,
    url: str = "",
    max_age_h: float = DEFAULT_MAX_AGE_H,
    out_root: str | Path | None = None,
) -> ImportResult:
    """Nhận PDF E-HSMT (+ Excel phạm vi cung cấp nếu có) của mã `ib` từ `src` (thư mục tải về hoặc một file).

    `url`: trang chi tiết TBMT đã tải (ghi vào manifest). Chỉ xét file sửa trong `max_age_h` giờ gần đây.
    """
    ib = re.sub(r"\s+", "", ib or "").upper()
    if not IB_RE.match(ib):
        return ImportResult(False, "invalid_args", ib, "Mã gói phải dạng IB + ≥ 8 chữ số")
    src_path = Path(src) if src else downloads_dir()
    pdfs = _candidates(src_path, {".pdf"}, max_age_h)
    if not pdfs:
        return ImportResult(False, "pdf_missing", ib, f"Không thấy PDF tải trong {max_age_h:g} giờ qua ở {src_path}")
    warns: list[str] = []
    chosen = None
    for p in pdfs:
        valid, found, pages = pdf_ib(p)
        if valid and found == ib:
            chosen = (p, pages)
            break
        if valid and found:
            warns.append(f"Bỏ qua {p.name}: PDF của {found}, không phải {ib}")
        elif not valid:
            warns.append(f"Bỏ qua {p.name}: không phải PDF hợp lệ")
        else:
            warns.append(f"Bỏ qua {p.name}: không thấy mã IB ở trang đầu (có thể là PDF scan)")
    if chosen is None:
        code = "pdf_wrong_ib" if any("PDF của" in w for w in warns) else "pdf_invalid"
        return ImportResult(False, code, ib, "Không có PDF nào đúng mã gói", canh_bao=warns)

    dest_dir = Path(out_root) / ib if out_root else hsmt_root() / ib
    dest_dir.mkdir(parents=True, exist_ok=True)
    tai_luc = _now()
    files = []
    pdf, pages = chosen
    dest, sha, existed = _store(pdf, dest_dir, f"E-HSMT_{ib}.pdf")
    files.append(
        {"loai": "e_hsmt_pdf", "ten": dest.name, "nguon": pdf.name, "bytes": pdf.stat().st_size,
         "so_trang": pages, "sha256": sha, "da_co": existed}
    )
    if dest.name != f"E-HSMT_{ib}.pdf":
        warns.append(f"Đã có E-HSMT_{ib}.pdf khác nội dung: lưu bản mới thành {dest.name} (có thể HSMT sửa đổi)")

    # Excel phạm vi cung cấp: chỉ nhận file tải sát thời điểm của PDF (±30 phút), không kiểm được mã IB bên trong.
    # `src` là một file PDF thì PDF không bị giới hạn tuổi, Excel đi kèm cũng vậy.
    pdf_mtime = pdf.stat().st_mtime
    thu_muc, tuoi = (src_path, max_age_h) if src_path.is_dir() else (pdf.parent, float("inf"))
    xls = [
        p for p in _candidates(thu_muc, {".xlsx", ".xls"}, tuoi)
        if abs(p.stat().st_mtime - pdf_mtime) <= 1800
    ]
    # Cổng đặt tên file Excel kèm mã IB ("Mẫu số 02B. ..._IB….xlsx"): ưu tiên file có đúng mã, bỏ file của gói khác.
    def _ib_in_name(p: Path) -> str:
        m = re.search(r"IB\d{8,}", p.name.upper())
        return m.group(0) if m else ""

    xls = [p for p in xls if _ib_in_name(p) in ("", ib)]
    xls.sort(key=lambda p: _ib_in_name(p) != ib)
    needs_review = False
    if not xls:
        warns.append("Chưa có Excel phạm vi cung cấp (nút 'Xuất Excel')")
    for x in xls:
        if kind := excel_kind(x):
            d, s, e = _store(x, dest_dir, f"Pham_vi_cung_cap_{ib}.{kind}")
            files.append({"loai": "pham_vi_xlsx", "ten": d.name, "nguon": x.name, "bytes": x.stat().st_size,
                          "sha256": s, "da_co": e})
            if _ib_in_name(x) != ib:
                warns.append("Excel phạm vi cung cấp được ghép theo thời điểm tải, tên file không có mã IB: cần xem")
                needs_review = True
                if len(xls) > 1:
                    warns.append(f"Có {len(xls)} file Excel tải cùng lúc; đã chọn {x.name}")
            break
        warns.append(f"Bỏ qua {x.name}: không phải Excel hợp lệ")

    manifest_path = dest_dir / "manifest.json"
    manifest = {"ma_tbmt": ib, "lan_tai": []}
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            bak = manifest_path.with_suffix(f".hong-{datetime.now(_VN_TZ):%Y%m%d%H%M%S}.json")
            manifest_path.rename(bak)
            warns.append(f"manifest.json cũ hỏng, đã đổi tên thành {bak.name}")
    manifest.setdefault("lan_tai", []).append({"tai_luc": tai_luc, "url": url or None, "files": files})
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    code = "needs_review" if needs_review else "ok"
    return ImportResult(True, code, ib, f"Đã lưu vào {dest_dir}", str(dest_dir), files, warns)
