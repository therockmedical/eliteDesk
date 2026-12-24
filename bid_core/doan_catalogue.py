"""Thư viện đoạn catalogue tái sử dụng (hạng mục 2.2, spec mục 3.3).

Nguồn là các tài liệu hãng/pháp lý được dẫn ở cột Bằng chứng của cấu hình chuẩn hãng đã khóa (1.19, 2.1), dạng
`<tên file> tr.N (hãng)`. `nap` tìm file trong kho catalogue, tách từng trang thành đoạn (file, sha256, trang, loại
nguồn, model) và gắn dòng cấu hình với đoạn có đúng model/mã hàng của dòng đó. Dòng không có mã, hoặc mã không nằm
trên trang được dẫn, thì gắn bằng `gan`: người hoặc LLM chỉ ra câu nguyên văn, code kiểm khớp (≥ 0,95) trên đúng
trang; không khớp thì không gắn. Trang không có lớp chữ: đoạn chép từ ảnh ở trạng thái `can_xem`; `doi_chieu_anh` so
nó với một lần đọc ảnh thứ hai (theo cách của `boc-tach-pdf`), khớp thì ghi "đã đối chiếu", không bao giờ thành "có".

Báo giá, bảng tự soạn (NCC) không vào thư viện. Dòng không có đoạn nào thì là "chưa có bằng chứng", không ai viết thay.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from bid_core.extract.quote import KHONG_KHOP, match_text, norm
from bid_core.parser.document import sha256_file
from bid_core.parser.pdf_reader import clean_page_text, read_pdf_pages, segment_page

DDL = """
CREATE TABLE IF NOT EXISTS kho_tai_lieu (
  sha256 TEXT PRIMARY KEY, file TEXT NOT NULL,   -- đường dẫn tương đối với kho catalogue
  loai_nguon TEXT NOT NULL CHECK (loai_nguon IN ('phap_ly','hang')),
  so_trang INTEGER NOT NULL, trang_anh TEXT NOT NULL,  -- JSON số trang gần như không có lớp chữ
  nap_luc TEXT NOT NULL DEFAULT (datetime('now')));
CREATE TABLE IF NOT EXISTS kho_tai_lieu_model (
  sha256 TEXT NOT NULL REFERENCES kho_tai_lieu, ma_model TEXT NOT NULL, PRIMARY KEY (sha256, ma_model));
CREATE TABLE IF NOT EXISTS kho_doan (
  id TEXT PRIMARY KEY, sha256 TEXT NOT NULL REFERENCES kho_tai_lieu, trang INTEGER NOT NULL, stt INTEGER NOT NULL,
  van_ban TEXT NOT NULL, cach_doc TEXT NOT NULL CHECK (cach_doc IN ('lop_chu','doc_anh')));
CREATE TABLE IF NOT EXISTS kho_doan_dong (       -- đoạn nào chứng minh dòng cấu hình nào
  dong_id TEXT NOT NULL REFERENCES dong_cau_hinh, doan_id TEXT NOT NULL REFERENCES kho_doan,
  quote TEXT NOT NULL, cach_gan TEXT NOT NULL CHECK (cach_gan IN ('ma','quote')),
  trang_thai TEXT NOT NULL CHECK (trang_thai IN ('khop','can_xem')), PRIMARY KEY (dong_id, doan_id));
CREATE TABLE IF NOT EXISTS kho_doan_doi_chieu (  -- đoạn chép từ ảnh khớp với lần đọc thứ hai
  doan_id TEXT PRIMARY KEY REFERENCES kho_doan, ban_doc_sha256 TEXT NOT NULL,
  luc TEXT NOT NULL DEFAULT (datetime('now')));
"""
TRANG_ANH_DUOI = 100  # trang có ít hơn ngần này chữ/số: coi là trang ảnh (lớp chữ chỉ có chân trang)
DAI_DOAN = 500  # catalogue thường không có dòng trống: đoạn dài hơn thì cắt ở ranh giới từ
_BC_RE = re.compile(r"^(?P<file>.+?\.pdf)(?:\s+tr\.(?P<trang>\d+))?(?:\s*\(.*\))?$", re.IGNORECASE)
CO, DOI_CHIEU, CAN_XEM = "co", "da_doi_chieu", "can_xem"
CHUA_DU, CHUA_CO = "chua_du", "chua_co_bang_chung"
NHAN = {CO: "Có đoạn bằng chứng", DOI_CHIEU: "Đã đối chiếu (trang ảnh, hai lần đọc khớp)",
        CAN_XEM: "Cần xem (đoạn chép từ trang ảnh)",
        CHUA_DU: "Bằng chứng chưa đủ (chỉ có tài liệu NCC)", CHUA_CO: "chưa có bằng chứng"}


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def _tach(bc: dict) -> tuple[str, int | None] | None:
    """Phần tử `bang_chung` → (tên file, trang); None nếu không phải tài liệu PDF của hãng/pháp lý."""
    if bc["loai_nguon"] not in ("phap_ly", "hang"):
        return None
    m = _BC_RE.match(_nfc(bc["mo_ta"]))
    return (m["file"], int(m["trang"]) if m["trang"] else None) if m else None


def _dong(conn, ma_model: str | None = None) -> list[dict]:
    """Dòng cấu hình chuẩn hãng ở phiên bản mới nhất của từng model."""
    rows = conn.execute(
        "SELECT id, ma_phan, ten_goc, model, nguon, bang_chung FROM dong_cau_hinh d WHERE giai_doan='chuan_hang'"
        " AND phien_ban=(SELECT MAX(phien_ban) FROM dong_cau_hinh WHERE giai_doan='chuan_hang' AND ma_phan=d.ma_phan)"
        " AND (? IS NULL OR ma_phan=?) ORDER BY id", (ma_model, ma_model)).fetchall()
    return [{"id": i, "ma_model": m, "ten": t, "model": md or "", "ma_hang": (n or "").removeprefix("Mã hàng "),
             "bang_chung": json.loads(bc or "[]")} for i, m, t, md, n, bc in rows]


def tach_doan(trang: str) -> list[str]:
    """Văn bản một trang → các đoạn, mỗi đoạn không quá DAI_DOAN ký tự."""
    out = []
    for para in segment_page(clean_page_text(trang)):
        while len(para) > DAI_DOAN:
            cat = para.rfind(" ", 1, DAI_DOAN)
            cat = cat if cat > 0 else DAI_DOAN
            out.append(para[:cat].strip())
            para = para[cat:].strip()
        if para:
            out.append(para)
    return out


def _doan_trang(conn, sha: str, trang: int, cach_doc: str = "lop_chu") -> list[tuple[str, str]]:
    return conn.execute("SELECT id, van_ban FROM kho_doan WHERE sha256=? AND trang=? AND cach_doc=? ORDER BY stt",
                        (sha, trang, cach_doc)).fetchall()


def _ma(d: dict) -> list[str]:
    """Mã nhận dạng của dòng: các mã trong ô Mã hàng, rồi ô Model (phần cách nhau bằng ' / ')."""
    out = []
    for o in (d["ma_hang"], d["model"]):
        for x in re.split(r"\s+/\s+", o):
            x = re.sub(r"\s*\(.*\)$", "", x).strip()
            if len(x) >= 3 and any(c.isdigit() for c in x) and x not in out:
                out.append(x)
    return out


def _gan_theo_ma(conn, d: dict, sha: str, trang: int) -> bool:
    for ma in _ma(d):
        mau = re.compile(r"(?<![\w-])" + re.escape(norm(ma)).replace(r"\ ", r"\s?").replace(r"\-", r"\s?-\s?") + r"(?![\w-])")
        for doan_id, vb in _doan_trang(conn, sha, trang):
            if mau.search(norm(vb)):
                conn.execute("INSERT OR IGNORE INTO kho_doan_dong VALUES (?,?,?,'ma','khop')", (d["id"], doan_id, ma))
                return True
    return False


def _tim_file(goc: Path) -> dict[str, list[Path]]:
    ix: dict[str, list[Path]] = {}
    for p in sorted(goc.rglob("*")):
        if p.suffix.lower() == ".pdf" and p.is_file():
            ix.setdefault(_nfc(p.name), []).append(p)
    return ix


def nap(conn, goc: str | Path) -> dict:
    """Nạp tài liệu được dẫn trong cấu hình chuẩn hãng và gắn đoạn theo mã. Chạy lại được, không nạp trùng."""
    goc = Path(goc)
    conn.executescript(DDL)
    ix = _tim_file(goc)
    sha_cua: dict[str, str | None] = {}
    loi: list[str] = []
    da_nap = 0
    with conn:
        for d in _dong(conn):
            for bc in d["bang_chung"]:
                if not (t := _tach(bc)):
                    continue
                ten, trang = t
                if ten not in sha_cua:
                    sha_cua[ten] = None
                    shas = {sha256_file(p): p for p in ix.get(ten, [])}
                    if len(shas) != 1:
                        loi.append(f"{ten}: " + ("không thấy file" if not shas else "nhiều file cùng tên, khác nội dung"))
                        continue
                    sha, p = next(iter(shas.items()))
                    rel = p.relative_to(goc).as_posix()
                    if conn.execute("SELECT 1 FROM kho_tai_lieu WHERE file=? AND sha256<>?", (rel, sha)).fetchone():
                        loi.append(f"{ten}: nội dung khác bản đã nạp, xem lại các dòng đang dẫn file này")
                        # bản cũ không còn trên đĩa: `tim` chỉ tra bản hiện tại (đoạn và liên kết cũ vẫn giữ)
                        conn.execute("DELETE FROM kho_tai_lieu_model WHERE sha256 IN"
                                     " (SELECT sha256 FROM kho_tai_lieu WHERE file=? AND sha256<>?)", (rel, sha))
                    sha_cua[ten] = sha
                    if not conn.execute("SELECT 1 FROM kho_tai_lieu WHERE sha256=?", (sha,)).fetchone():
                        pages = read_pdf_pages(p)
                        conn.execute("INSERT INTO kho_tai_lieu (sha256, file, loai_nguon, so_trang, trang_anh)"
                                     " VALUES (?,?,?,?,?)",
                                     (sha, rel, bc["loai_nguon"], len(pages), json.dumps([i for i, tr in enumerate(pages, 1)
                                                  if sum(map(str.isalnum, tr)) < TRANG_ANH_DUOI])))
                        for n, tr in enumerate(pages, 1):
                            conn.executemany("INSERT INTO kho_doan VALUES (?,?,?,?,?,'lop_chu')",
                                             [(f"{sha[:12]}:{n}.{k}", sha, n, k, vb)
                                              for k, vb in enumerate(tach_doan(tr), 1)])
                        da_nap += 1
                if not (sha := sha_cua[ten]):
                    continue
                conn.execute("INSERT OR IGNORE INTO kho_tai_lieu_model VALUES (?,?)", (sha, d["ma_model"]))
                if trang:
                    _gan_theo_ma(conn, d, sha, trang)
    return {"tai_lieu_moi": da_nap, "loi": loi, "model": tong_hop(conn)}


def _tai_lieu(conn, d: dict, ten: str) -> str | None:
    for sha, f in conn.execute("SELECT t.sha256, file FROM kho_tai_lieu t JOIN kho_tai_lieu_model m USING (sha256)"
                               " WHERE ma_model=? ORDER BY nap_luc DESC", (d["ma_model"],)):
        if f.rsplit("/", 1)[-1] == _nfc(ten):
            return sha
    return None


def gan(conn, ds: list[dict]) -> dict:
    """Gắn đoạn theo câu nguyên văn: [{ma_model, ten, model?, file?, trang?, quote}].

    `file`/`trang` bỏ trống thì thử mọi trang được dẫn ở cột Bằng chứng của dòng. Câu phải khớp lớp chữ của trang;
    không khớp mà có đúng một trang ảnh thì lưu câu thành đoạn `doc_anh` của trang đó, trạng thái `can_xem`.
    Câu chép từ ảnh thay các câu cũ của dòng trên cùng trang; một dòng cần nhiều câu thì ghi trong cùng một lần gọi.
    """
    conn.executescript(DDL)
    da_gan, loi = 0, []
    da_thay: set = set()
    with conn:
        for g in ds:
            nhan = f"{g['ma_model']} | {g['ten']}"
            dong = [d for d in _dong(conn, g["ma_model"]) if d["ten"] == g["ten"].strip()
                    and ("model" not in g or d["model"] == (g["model"] or ""))]
            if len(dong) != 1:
                loi.append(f"{nhan}: {'không thấy dòng' if not dong else 'nhiều dòng trùng tên, ghi thêm model'}")
                continue
            if not norm(g.get("quote") or ""):
                loi.append(f"{nhan}: thiếu quote")
                continue
            d = dong[0]
            noi = ([(g["file"], g["trang"])] if g.get("file") and g.get("trang")
                   else [t for bc in d["bang_chung"] if (t := _tach(bc)) and t[1]])
            noi_sha = [(sha, trang) for ten, trang in noi if (sha := _tai_lieu(conn, d, ten))]
            quote = g["quote"].strip()
            anh = [x for x in noi_sha if _la_trang_anh(conn, *x)]
            if any(_gan_lop_chu(conn, d, *x, quote) for x in noi_sha):
                da_gan += 1
            elif len(anh) == 1:
                if (khoa := (d["id"], *anh[0])) not in da_thay:
                    da_thay.add(khoa)
                    conn.execute("DELETE FROM kho_doan_dong WHERE dong_id=? AND trang_thai='can_xem' AND doan_id IN"
                                 " (SELECT id FROM kho_doan WHERE sha256=? AND trang=?)", khoa)
                _gan_doc_anh(conn, d, *anh[0], quote)
                da_gan += 1
            elif anh:
                loi.append(f"{nhan}: dẫn nhiều trang ảnh, ghi rõ file và trang")
            else:
                loi.append(f"{nhan}: câu không khớp trang nào đã dẫn ({', '.join(f'{f} tr.{t}' for f, t in noi)})")
    return {"da_gan": da_gan, "loi": loi}


def _la_trang_anh(conn, sha: str, trang: int) -> bool:
    return trang in json.loads(conn.execute("SELECT trang_anh FROM kho_tai_lieu WHERE sha256=?", (sha,)).fetchone()[0])


def _gan_lop_chu(conn, d: dict, sha: str, trang: int, quote: str) -> bool:
    ds = _doan_trang(conn, sha, trang)
    tt, _, dau, _ = match_text(quote, " ".join(vb for _, vb in ds))
    if tt == KHONG_KHOP:
        return False
    cuoi = 0
    for doan_id, vb in ds:  # đoạn chứa chỗ bắt đầu của câu
        cuoi += len(vb) + 1
        if dau < cuoi:
            break
    conn.execute("INSERT OR REPLACE INTO kho_doan_dong VALUES (?,?,?,'quote','khop')", (d["id"], doan_id, quote))
    return True


def _gan_doc_anh(conn, d: dict, sha: str, trang: int, quote: str) -> None:
    doan_id = next((i for i, vb in _doan_trang(conn, sha, trang, "doc_anh") if vb == quote), None)
    if not doan_id:
        stt = 1 + conn.execute("SELECT COALESCE(MAX(stt),0) FROM kho_doan WHERE sha256=? AND trang=?",
                               (sha, trang)).fetchone()[0]
        doan_id = f"{sha[:12]}:{trang}.{stt}"
        conn.execute("INSERT INTO kho_doan VALUES (?,?,?,?,?,'doc_anh')", (doan_id, sha, trang, stt, quote))
    conn.execute("INSERT OR REPLACE INTO kho_doan_dong VALUES (?,?,?,'quote','can_xem')", (d["id"], doan_id, quote))


def _bo_trinh_bay(s: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[|*#:]+|-{3,}", " ", s)).strip()


def _khop_ban_doc(quote: str, ban_doc: str) -> bool:
    """Khớp ≥ 0,95 và mọi từ có chữ số (mã hàng, con số) phải nguyên vẹn trong chỗ khớp."""
    q, t = _bo_trinh_bay(quote), _bo_trinh_bay(ban_doc)
    tt, _, a, b = match_text(q, t)
    if tt == KHONG_KHOP:
        return False
    tu = lambda s: {w.strip(".,;()/") for w in norm(s).split() if any(c.isdigit() for c in w)}
    dau, cuoi = t.rfind(" ", 0, a) + 1, t.find(" ", b)  # mở ra trọn từ: "100 mm" không khớp vào "2100 mm"
    return tu(q) <= tu(t[dau:cuoi if cuoi >= 0 else len(t)])


def doi_chieu_anh(conn, thu_muc: str | Path) -> dict:
    """So câu chép từ trang ảnh với lần đọc thứ hai, mỗi trang một file `<tên file>-tr<N>.md` trong `thu_muc`.

    Chạy lại thì xét lại từ đầu các trang có bản đọc. Trả số dòng khớp và các dòng lệch để người xem."""
    conn.executescript(DDL)
    ban_doc = {_nfc(p.name).lower(): p for p in Path(thu_muc).glob("*.md")}
    khop, lech, thieu = 0, [], set()
    with conn:
        for doan_id, vb, file, trang in conn.execute(
                "SELECT DISTINCT o.id, o.van_ban, t.file, o.trang FROM kho_doan o JOIN kho_tai_lieu t USING (sha256)"
                " JOIN kho_doan_dong l ON l.doan_id=o.id WHERE o.cach_doc='doc_anh'").fetchall():
            ten = file.rsplit("/", 1)[-1]
            p = next((ban_doc[k] for g in (ten, ten[:-4]) if (k := f"{g}-tr{trang}.md".lower()) in ban_doc), None)
            if p is None:
                thieu.add(f"{ten} tr.{trang}")
                continue
            conn.execute("DELETE FROM kho_doan_doi_chieu WHERE doan_id=?", (doan_id,))
            if _khop_ban_doc(vb, p.read_text(encoding="utf-8")):
                conn.execute("INSERT INTO kho_doan_doi_chieu (doan_id, ban_doc_sha256) VALUES (?,?)",
                             (doan_id, sha256_file(p)))
                khop += 1
            else:
                lech.append({"file": ten, "trang": trang, "quote": vb})
    return {"cau_khop": khop, "cau_lech": lech, "trang_chua_doc_lai": sorted(thieu)}


def bang(conn, ma_model: str | None = None) -> list[dict]:
    """Mỗi dòng cấu hình kèm trạng thái bằng chứng và các đoạn đã gắn."""
    conn.executescript(DDL)
    out = []
    for d in _dong(conn, ma_model):
        doan = [dict(zip(("quote", "trang_thai", "van_ban", "trang", "file", "loai_nguon", "doi_chieu"), r, strict=True))
                for r in conn.execute(
                    "SELECT l.quote, l.trang_thai, o.van_ban, o.trang, t.file, t.loai_nguon, c.doan_id IS NOT NULL"
                    " FROM kho_doan_dong l JOIN kho_doan o ON o.id=l.doan_id JOIN kho_tai_lieu t USING (sha256)"
                    " LEFT JOIN kho_doan_doi_chieu c ON c.doan_id=o.id WHERE l.dong_id=?"
                    " ORDER BY t.loai_nguon DESC, o.trang, o.stt", (d["id"],))]
        if any(x["trang_thai"] == "khop" for x in doan):
            tt = CO
        elif doan and all(x["doi_chieu"] for x in doan):
            tt = DOI_CHIEU
        elif doan:
            tt = CAN_XEM
        elif d["bang_chung"] and all(b["loai_nguon"] == "ncc_tu_soan" for b in d["bang_chung"]):
            tt = CHUA_DU
        else:
            tt = CHUA_CO
        out.append({**d, "trang_thai": tt, "doan": doan})
    return out


def tong_hop(conn) -> dict[str, dict[str, int]]:
    kq: dict[str, dict[str, int]] = {}
    for d in bang(conn):
        m = kq.setdefault(d["ma_model"], {"so_dong": 0, **dict.fromkeys(NHAN, 0)})
        m["so_dong"] += 1
        m[d["trang_thai"]] += 1
    return kq


def tim(conn, ma_model: str, tu_khoa: str, toi_da: int = 10) -> list[dict]:
    """Đoạn trong tài liệu của model có đủ mọi từ khóa (không phân biệt hoa thường), kèm file, trang, loại nguồn."""
    conn.executescript(DDL)
    tu = norm(tu_khoa).split()
    if not tu:
        return []
    out = []
    for r in conn.execute(
            "SELECT o.van_ban, t.file, o.trang, t.loai_nguon, o.cach_doc FROM kho_doan o JOIN kho_tai_lieu t"
            " USING (sha256) JOIN kho_tai_lieu_model m USING (sha256) WHERE m.ma_model=?"
            " ORDER BY t.loai_nguon DESC, t.file, o.trang, o.stt", (ma_model,)):
        vb = norm(r[0])
        if all(w in vb for w in tu):
            out.append(dict(zip(("van_ban", "file", "trang", "loai_nguon", "cach_doc"), r, strict=True)))
            if len(out) >= toi_da:
                break
    return out


def xuat(conn, xlsx: str | Path) -> dict:
    """Xuất bảng dòng cấu hình ↔ đoạn bằng chứng để người duyệt xem."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "TongHop"
    ws.append(["Mã model", "Số dòng", *NHAN.values()])
    for m, v in tong_hop(conn).items():
        ws.append([m, v["so_dong"], *(v[k] for k in NHAN)])
    w2 = wb.create_sheet("DoanBangChung")
    w2.append(["Mã model", "Tên hàng hóa", "Model", "Mã hàng", "Trạng thái", "Câu/mã khớp", "Đoạn nguyên văn", "File",
               "Trang", "Loại nguồn"])
    for d in bang(conn):
        for x in d["doan"] or [{}]:
            w2.append([d["ma_model"], d["ten"], d["model"], d["ma_hang"], NHAN[d["trang_thai"]], x.get("quote"),
                       x.get("van_ban"), x.get("file", "").rsplit("/", 1)[-1], x.get("trang"),
                       {"hang": "hãng", "phap_ly": "pháp lý"}.get(x.get("loai_nguon"))])
            if d["trang_thai"] not in (CO, DOI_CHIEU):
                w2.cell(w2.max_row, 5).fill = PatternFill("solid", fgColor="FFF2CC")
    for s, rong in ((ws, (26, 10, 20, 32, 32, 40, 20)), (w2, (22, 40, 24, 18, 22, 40, 70, 40, 8, 12))):
        for i, r in enumerate(rong):
            s.column_dimensions["ABCDEFGHIJ"[i]].width = r
        for c in s[1]:
            c.font = Font(bold=True)
            c.fill = PatternFill("solid", fgColor="D9E1F2")
        for row in s.iter_rows():
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
        s.freeze_panes = "B2"
        s.auto_filter.ref = s.dimensions
    wb.save(xlsx)
    return {"file": str(xlsx), "model": tong_hop(conn)}
