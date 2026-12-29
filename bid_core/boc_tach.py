"""Bóc tách giấy tờ PDF/ảnh scan để lập HSDT: mỗi trang thành một file chữ, kiểm được câu trích.

Trang có lớp chữ thì lấy bằng code. Trang ảnh, và trang ảnh có lớp chữ do máy quét chèn vào (hay sai dấu, sai số), thì kết
xuất ra PNG để phiên Claude Code nhìn ảnh chép lại vào `tr-<N>.md`; chạy lại lệnh là biết còn trang nào chưa đọc. Cách chia
"thử lớp chữ trước, chỉ đọc ảnh trang cần đọc" theo ý của skill `boc-tach-pdf` (repo xlvp), code viết riêng.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pypdfium2 as pdfium

from bid_core.doan_catalogue import _khop_ban_doc
from bid_core.parser.document import sha256_file
from bid_core.parser.pdf_reader import MIN_CHARS_PER_PAGE, _count_alnum
from bid_core.parser.text import normalize

LOP_CHU, ANH = "lop_chu", "anh"
KHOP, DOC_ANH, LECH, CHUA_DOC = "khop", "doc_anh", "lech", "chua_doc"
KET_QUA = {KHOP: "Khớp lớp chữ của file", DOC_ANH: "Đọc từ ảnh, người kiểm lại với bản gốc",
           LECH: "KHÔNG KHỚP trang đã dẫn", CHUA_DOC: "Trang chưa được bóc tách"}
DUOI_ANH = (".png", ".jpg", ".jpeg")
_CANH_DAI = 2200  # pixel: chữ 8pt trên trang A4 vẫn đọc được
_ANH_PHU = 0.7  # ảnh phủ từ 70% trang trở lên thì coi là bản scan, dù có lớp chữ
_KY_TU_HONG = re.compile("[\ufffd\ue000-\uf8ff]")  # font nhúng thiếu bảng mã: ≤, °, µ hoặc dấu đầu dòng
_TI_LE_HONG = 0.02  # quá mức này thì lớp chữ hỏng, đọc ảnh; ít hơn thì đánh dấu `[ký hiệu?]`


def _thu_muc(ra: Path, f: Path) -> Path:
    ten = re.sub(r'[<>:"/\\|?*]', "_", f.stem)[:50].strip(" .")
    return ra / f"{ten}-{sha256_file(f)[:12]}"


def _la_scan(trang) -> bool:
    """Ảnh phủ gần hết trang mà không có chữ nào in đè lên: lớp chữ nếu có là chữ ẩn của máy quét. Ảnh chỉ làm nền thì
    chữ vẽ sau ảnh, nhìn thấy được, là chữ thật của file."""
    w, h = trang.get_size()
    scan = False
    for o in trang.get_objects(filter=[pdfium.raw.FPDF_PAGEOBJ_IMAGE, pdfium.raw.FPDF_PAGEOBJ_TEXT]):
        if o.type == pdfium.raw.FPDF_PAGEOBJ_TEXT:
            if pdfium.raw.FPDFTextObj_GetTextRenderMode(o.raw) != pdfium.raw.FPDF_TEXTRENDERMODE_INVISIBLE:
                scan = False
            continue
        trai, duoi, phai, tren = o.get_bounds()
        if (min(phai, w) - max(trai, 0)) * (min(tren, h) - max(duoi, 0)) >= _ANH_PHU * w * h:
            scan = True
    return scan


def _boc_pdf(f: Path, d: Path) -> dict[int, str]:
    loai = {}
    pdf = pdfium.PdfDocument(f)
    try:
        for i in range(len(pdf)):
            trang, n = pdf[i], i + 1
            chu = normalize(trang.get_textpage().get_text_range())
            hong = len(_KY_TU_HONG.findall(chu))
            if _count_alnum(chu) >= MIN_CHARS_PER_PAGE and hong <= _TI_LE_HONG * len(chu) and not _la_scan(trang):
                loai[n] = LOP_CHU
                (d / f"tr-{n}.md").write_text(_KY_TU_HONG.sub("[ký hiệu?]", chu), encoding="utf-8")
                continue
            loai[n] = ANH
            if not (d / f"tr-{n}.png").exists():
                trang.render(scale=_CANH_DAI / max(trang.get_size())).to_pil().save(d / f"tr-{n}.png")
    finally:
        pdf.close()
    return loai


def boc(nguon: list[str | Path], ra: str | Path) -> dict:
    """Bóc từng file (thư mục thì lấy mọi PDF, ảnh bên trong). Trả ảnh còn phải đọc; không trả nội dung giấy tờ."""
    ra, ds, loi = Path(ra), [], []
    for x in map(Path, nguon):
        if x.is_dir():
            ds += sorted(p for p in x.rglob("*") if p.suffix.lower() in (".pdf", *DUOI_ANH))
        elif x.is_file() and x.suffix.lower() in (".pdf", *DUOI_ANH):
            ds.append(x)
        else:
            loi.append(f"{x}: không thấy, hoặc không phải PDF, PNG, JPG")
    out = []
    for f in ds:
        d = _thu_muc(ra, f)
        d.mkdir(parents=True, exist_ok=True)
        try:
            if f.suffix.lower() == ".pdf":
                loai = _boc_pdf(f, d)
            else:
                loai = {1: ANH}
                shutil.copyfile(f, d / f"tr-1{f.suffix.lower()}")
        except pdfium.PdfiumError as e:  # có mật khẩu hoặc hỏng
            loi.append(f"{f.name}: không mở được ({e})")
            shutil.rmtree(d) if not any(d.iterdir()) else None
            continue
        (d / "trang.json").write_text(json.dumps({"file": f.name, "sha256": sha256_file(f), "trang": loai},
                                                 ensure_ascii=False, indent=1), encoding="utf-8")
        can = [n for n, k in loai.items() if k == ANH and not _da_doc(d, n)]
        out.append({"file": f.name, "thu_muc": str(d), "so_trang": len(loai),
                    "trang_lop_chu": sum(k == LOP_CHU for k in loai.values()),
                    "can_doc": [str(next(d.glob(f"tr-{n}.[pj]*"))) for n in can]})
    return {"file": out, "con_phai_doc": sum(len(x["can_doc"]) for x in out), "loi": loi}


def _da_doc(d: Path, n: int) -> bool:
    p = d / f"tr-{n}.md"
    return p.is_file() and bool(p.read_text(encoding="utf-8").strip())


def ngay_la(gia_tri: str, quote: str) -> list[str]:
    """Ngày dd/mm/yyyy trong giá trị mà câu trích ghi ngày khác, nhất là đảo ngày với tháng (2027-04-05 là 05/04/2027)."""
    co = {(int(d), int(m), n) for d, m, n in re.findall(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b", quote)}
    co |= {(int(d), int(m), n) for n, m, d in re.findall(r"\b(\d{4})[/.-](\d{1,2})[/.-](\d{1,2})\b", quote)}
    co |= {(int(d), int(m), n) for d, m, n in re.findall(r"(\d{1,2})\s+tháng\s+(\d{1,2})\s+năm\s+(\d{4})", quote)}
    return [f"{d}/{m}/{n}" for d, m, n in re.findall(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", gia_tri)
            if co and (int(d), int(m), n) not in co]


def kiem_trich(f: str | Path, ra: str | Path, trang: int, quote: str) -> str:
    """Câu trích có trên trang đã bóc không. Tìm theo sha256 nên file đổi nội dung thì phải bóc lại."""
    d = next(Path(ra).glob(f"*-{sha256_file(Path(f))[:12]}"), None)
    if not d or not (d / "trang.json").is_file() or not _da_doc(d, trang):
        return CHUA_DOC
    if not quote.strip() or not _khop_ban_doc(quote, (d / f"tr-{trang}.md").read_text(encoding="utf-8")):
        return LECH
    loai = json.loads((d / "trang.json").read_text(encoding="utf-8"))["trang"]
    return KHOP if loai.get(str(trang)) == LOP_CHU else DOC_ANH
