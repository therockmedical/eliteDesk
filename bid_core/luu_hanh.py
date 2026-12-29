"""Kiểm phân loại và số lưu hành của hàng chào (hạng mục 2.7, spec 3.4.4).

`chuan_bi` lập phiếu: máy chính và món của hãng khác, mỗi món một mục (thiết bị dùng kết hợp phải phân loại riêng, Điều 5
khoản 4 NĐ 98/2021). Người/LLM chép thông tin từ giấy tờ đã bóc tách vào phiếu, mỗi ô kèm trang và câu nguyên văn. `kiem`
so câu với bản bóc tách rồi mới áp luật: loại giấy theo loại A/B/C/D, đúng model, chủ sở hữu, nước sản xuất, còn hiệu lực
ở ngày đóng thầu. Kết quả là cờ (chặn / cần xem / tham khảo) kèm Điều, khoản, không phải kết luận. Giấy chưa có thì ghi
"chưa có bằng chứng"; câu trích không khớp thì giá trị đó không được dùng để kết luận.
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import date
from pathlib import Path

from bid_core import boc_tach

CHAN, CAN_XEM, THAM_KHAO = "chan", "can_xem", "tham_khao"
MUC = {CHAN: "Chặn", CAN_XEM: "Cần xem", THAM_KHAO: "Tham khảo"}
DAT = "dat"
KET_LUAN = {CHAN: "Có điểm chặn", CAN_XEM: "Cần xem", DAT: "Giấy tờ đã kiểm, chưa thấy vướng",
            "khong_ap_dung": "Không áp dụng"}
LOAI_HANG = {"tbyt": "Thiết bị y tế", "phan_mem": "Phần mềm dùng cho thiết bị y tế",
             "khong_phai_tbyt": "Không phải thiết bị y tế", "": "Chưa xác định"}
LOAI_GIAY = {"cong_bo": "Công bố tiêu chuẩn áp dụng", "dklh": "Giấy chứng nhận đăng ký lưu hành",
             "gpnk": "Giấy phép nhập khẩu", "phan_loai_cd": "Bản phân loại C, D (nhập khẩu không cần giấy phép)",
             "dang_ky_ivd": "Số đăng ký lưu hành sinh phẩm chẩn đoán in vitro"}
O_PHAN_LOAI = ("so", "ngay", "loai", "chung_loai", "ma_san_pham", "chu_so_huu_thiet_bi", "nuoc_san_xuat")
O_LUU_HANH = ("so", "ngay", "loai", "chung_loai", "ma_san_pham", "chu_so_huu_thiet_bi", "nuoc_san_xuat",
              "chu_so_huu_so_luu_hanh", "het_han")
TEN_O = {"so": "số", "ngay": "ngày cấp", "loai": "loại A/B/C/D", "chung_loai": "chủng loại", "ma_san_pham": "mã sản phẩm",
         "chu_so_huu_thiet_bi": "chủ sở hữu thiết bị", "nuoc_san_xuat": "nước sản xuất",
         "chu_so_huu_so_luu_hanh": "chủ sở hữu số lưu hành", "het_han": "ngày hết hạn"}
ND98, HET_CHUYEN_TIEP = date(2022, 1, 1), date(2025, 6, 30)
_KHONG_XET = ("tài liệu", "dịch vụ", "phần mềm")
_LA_TAI_LIEU = re.compile(r"^(?:bộ |bản )?(?:tài liệu|hướng dẫn|hdsd)", re.IGNORECASE)
_NUOC = {"nhatban": "jp", "japan": "jp", "my": "us", "hoaky": "us", "usa": "us", "unitedstates": "us",
         "unitedstatesofamerica": "us", "duc": "de", "germany": "de", "phap": "fr", "france": "fr", "hanquoc": "kr",
         "korea": "kr", "republicofkorea": "kr", "southkorea": "kr", "trungquoc": "cn", "china": "cn", "halan": "nl",
         "netherlands": "nl", "thuydien": "se", "sweden": "se", "thonhiky": "tr", "turkey": "tr", "turkiye": "tr",
         "vietnam": "vn", "y": "it", "italy": "it", "anh": "gb", "unitedkingdom": "gb"}


def _gon(s: str) -> str:
    """Bỏ dấu, khoảng trắng, dấu câu: so tên không phụ thuộc cách xuống dòng trong ô bảng."""
    s = unicodedata.normalize("NFD", str(s).replace("đ", "d").replace("Đ", "D")).casefold()
    return "".join(c for c in s if c.isalnum())


def _tu(s: str) -> list[str]:
    s = unicodedata.normalize("NFC", str(s)).casefold()
    return re.findall(r"\w+(?:[-./]\w+)*", s)


def _nuoc(s: str) -> str:
    return _NUOC.get(_gon(s), _gon(s))


def _ngay(s: str) -> date | None:
    if m := re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", s.strip()):
        try:
            return date(int(m[3]), int(m[2]), int(m[1]))
        except ValueError:
            return None
    return None


def _co_trong(o: str, gia_tri: str, quote: str) -> bool:
    """Giá trị có trong câu trích không. Ngày: đủ ngày, tháng, năm (số lưu hành đóng dấu ngày tách rời năm)."""
    if o in ("ngay", "het_han"):
        n = _ngay(gia_tri)
        if not n or boc_tach.ngay_la(gia_tri, quote):
            return False
        so = [int(x) for x in re.findall(r"\d+", quote)]
        return all(so.count(x) >= [n.day, n.month, n.year].count(x) for x in (n.day, n.month, n.year))
    if o == "loai":
        return bool(re.search(rf"(?<!\w){re.escape(gia_tri)}(?!\w)", quote))
    return bool(_gon(gia_tri)) and _gon(gia_tri) in _gon(quote)


def chung_loai_khop(model: str, ma_hang: str, giay: list[str]) -> str:
    """So model chào với chủng loại, mã sản phẩm trên giấy: `dung`, `dong_may` (giấy ghi chung hoặc khác mức chi tiết)
    hoặc `khac`."""
    chao = [x for x in (model, ma_hang) if _gon(x)]
    if any(_gon(g) == _gon(c) for g in giay for c in chao):
        return "dung"
    for g in giay:
        for c in chao:
            ngan, dai = sorted((_tu(g), _tu(c)), key=lambda t: (len(t), len("".join(t))))
            if not ngan or dai[:len(ngan) - 1] != ngan[:-1]:
                continue
            duoi = dai[len(ngan) - 1].removeprefix(ngan[-1]) if dai[len(ngan) - 1].startswith(ngan[-1]) else None
            if duoi is not None and not duoi[:1].isdigit():  # '750' và '750VE' là gần nhau, 'X1' và 'X10' thì không
                return "dong_may"
    return "khac"


class _Giay:
    """Một giấy trong phiếu: chỉ đưa ra giá trị có câu trích khớp với bản bóc tách."""

    def __init__(self, d: dict, ten: str, o: tuple[str, ...], goc: Path, boc: Path | None):
        self.ten, self.loi, self.o, self.tu_anh = ten, [], {}, False
        self.f = goc / d["nguon"] if d.get("nguon") else None
        self.co = bool(self.f and self.f.is_file())
        if self.f and not self.co:
            self.loi.append(f"{ten}: không thấy file {self.f.name}")
        if not self.co:
            return
        for k in o:
            for x in ds if isinstance(ds := d.get(k) or [], list) else [ds]:
                if not x.get("gia_tri"):
                    continue
                cau = x["quote"] if isinstance(x["quote"], list) else [x["quote"]]
                kq = [boc_tach.kiem_trich(self.f, boc, x["trang"], c) if boc else boc_tach.CHUA_DOC for c in cau]
                sai = next((q for q in kq if q in (boc_tach.LECH, boc_tach.CHUA_DOC)), None)
                if sai or not kq:
                    self.loi.append(f"{ten}, {TEN_O[k]}: {boc_tach.KET_QUA[sai or boc_tach.LECH].lower()}, không dùng")
                elif not _co_trong(k, x["gia_tri"], " ".join(cau)):
                    self.loi.append(f"{ten}, {TEN_O[k]}: '{x['gia_tri']}' không có trong câu trích, không dùng")
                else:
                    self.tu_anh |= boc_tach.DOC_ANH in kq
                    self.o.setdefault(k, []).append(x["gia_tri"].strip())

    def __getitem__(self, k: str) -> str:
        return (self.o.get(k) or [""])[0]


def _hieu_luc(g: _Giay, loai: str, nguon_goc: str, khan_cap: bool, dong: date | None, co) -> None:
    ngay, het = _ngay(g["ngay"]), _ngay(g["het_han"])

    def qua_han(han: date, dieu: str, them: str = "") -> None:
        if dong is None:
            co(CAN_XEM, f"Giấy dùng được đến {han:%d/%m/%Y}; chưa có ngày đóng thầu để so" + them, dieu)
        elif dong > han:
            co(CHAN, f"Giấy hết giá trị ngày {han:%d/%m/%Y}, trước ngày đóng thầu {dong:%d/%m/%Y}" + them, dieu)

    if ngay and dong and ngay > dong:
        co(CHAN, f"Giấy cấp ngày {ngay:%d/%m/%Y}, sau ngày đóng thầu", "Điều 22 khoản 1 điểm a")
    if not ngay:
        co(CAN_XEM, "Chưa có ngày cấp đã kiểm: chưa biết giấy theo quy định cũ hay mới", "Điều 76 khoản 2, 3")
        return
    da_nhap = ". Hàng đã nhập trước ngày đó thì phải có tờ khai hải quan và hỏi pháp chế"
    if loai == "phan_loai_cd":
        return qua_han(HET_CHUYEN_TIEP, "Điều 76 khoản 2 điểm d", da_nhap)
    if loai == "gpnk":
        if ngay < ND98:
            return qua_han(HET_CHUYEN_TIEP, "Điều 76 khoản 2 điểm a, b", da_nhap)
        co(CAN_XEM, "Giấy phép nhập khẩu cấp từ 2022 chỉ cho trường hợp riêng (nghiên cứu, cấp bách, viện trợ, cá nhân, ODA)"
           " hoặc hồ sơ nộp trước 2022 (hết giá trị 30/06/2025): xem có đúng mục đích gói thầu", "Điều 48 khoản 1; Điều 76 khoản 4 điểm d")
    elif loai == "dang_ky_ivd" and ngay < date(2020, 1, 1):
        return qua_han(HET_CHUYEN_TIEP, "Điều 76 khoản 3 điểm c")
    han_tren_giay = ("Điều 21 khoản 3" if khan_cap else "Điều 76 khoản 3 điểm d" if loai == "dang_ky_ivd" else
                     "Điều 76 khoản 3 điểm b" if loai == "dklh" and ngay < ND98 and nguon_goc == "trong_nuoc" else "")
    if het:
        qua_han(het, han_tren_giay or "Thời hạn ghi trên giấy")
    elif han_tren_giay:
        co(CAN_XEM, "Loại giấy này có thời hạn ghi trên giấy: cần chép ngày hết hạn", han_tren_giay)


def kiem_mon(m: dict, dong: date | None, goc: Path, boc: Path | None) -> dict:
    """Một món hàng → {ket_luan, co: [{muc, noi_dung, can_cu}], ...}."""
    cos: list[dict] = []

    def co(muc: str, noi_dung: str, can_cu: str = "") -> None:
        cc = f"{can_cu} NĐ 98/2021/NĐ-CP" if can_cu.startswith("Điều") and "NĐ" not in can_cu else can_cu
        cos.append({"muc": muc, "noi_dung": noi_dung, "can_cu": cc})

    ra = {**{k: m.get(k, "") for k in ("ma", "ten", "model", "hang")}, "loai": "", "so_luu_hanh": "", "ngay_cap": "",
          "chu_so_huu_so_luu_hanh": "", "co": cos}
    lh = m.get("loai_hang") or ""
    if lh == "phan_mem":
        co(THAM_KHAO, "Phần mềm dùng cho thiết bị y tế không thuộc diện phân loại, cấp số lưu hành", "Điều 3 khoản 8 điểm a")
        return {**ra, "ket_luan": "khong_ap_dung"}
    if lh == "khong_phai_tbyt":
        co(THAM_KHAO if m.get("ly_do") else CAN_XEM, m.get("ly_do") or "Khai không phải thiết bị y tế mà chưa ghi căn cứ")
        return {**ra, "ket_luan": "khong_ap_dung" if m.get("ly_do") else CAN_XEM}
    if not lh:
        co(CAN_XEM, "Chưa xác định món này có phải thiết bị y tế không; nếu phải thì cần phân loại và số lưu hành riêng",
           "Điều 5 khoản 4")
        if not any((m.get(k) or {}).get("nguon") for k in ("phan_loai", "luu_hanh")):
            return {**ra, "ket_luan": CAN_XEM}

    pl = _Giay(m.get("phan_loai") or {}, "Bản phân loại", O_PHAN_LOAI, goc, boc)
    dlh = m.get("luu_hanh") or {}
    slh = _Giay(dlh, "Giấy lưu hành", O_LUU_HANH, goc, boc)
    for g in (pl, slh):
        for x in g.loi:
            co(CAN_XEM, x)
        if g.tu_anh:
            co(THAM_KHAO, f"{g.ten}: chép từ trang scan, người kiểm lại với bản gốc")
    if not pl.co:
        co(CAN_XEM, "Bản kết quả phân loại: chưa có bằng chứng", "Điều 5 khoản 6")
    if not slh.co:
        co(CHAN if lh == "tbyt" else CAN_XEM, "Số lưu hành: chưa có bằng chứng", "Điều 22 khoản 1 điểm a")

    loai_giay = dlh.get("loai_giay", "")
    if slh.co and loai_giay not in LOAI_GIAY:
        co(CAN_XEM, "Chưa ghi đúng loại giấy lưu hành (loai_giay)")
    rr = slh["loai"] or pl["loai"]
    ra.update(loai=rr, so_luu_hanh=slh["so"], ngay_cap=slh["ngay"], chu_so_huu_so_luu_hanh=slh["chu_so_huu_so_luu_hanh"])
    if (slh.co or pl.co) and not rr:
        co(CAN_XEM, "Chưa có loại A/B/C/D đã kiểm trên giấy tờ", "Điều 4")
    if slh["loai"] and pl["loai"] and slh["loai"] != pl["loai"]:
        co(CHAN, f"Hai giấy ghi loại khác nhau: phân loại {pl['loai']}, lưu hành {slh['loai']}", "Điều 38 khoản 12")
    if slh.co and not slh["so"]:
        co(CAN_XEM, "Chưa có số lưu hành đã kiểm trên giấy", "Điều 21 khoản 1")
    if rr in ("C", "D") and loai_giay == "cong_bo":
        co(CHAN, f"Loại {rr} phải có giấy chứng nhận đăng ký lưu hành, giấy đang có là công bố tiêu chuẩn áp dụng",
           "Điều 21 khoản 1 điểm b")
    elif rr in ("A", "B") and loai_giay == "dklh":
        cu = (n := _ngay(slh["ngay"])) and n < ND98
        co(THAM_KHAO if cu else CAN_XEM, f"Loại {rr} dùng số công bố tiêu chuẩn áp dụng, giấy đang có là đăng ký lưu hành"
           + (" cấp trước 2022, vẫn có giá trị" if cu else ""),
           "Điều 76 khoản 3" if cu else "Điều 21 khoản 1 điểm a")
    if slh.co:
        _hieu_luc(slh, loai_giay, m.get("nguon_goc", ""), bool(dlh.get("cap_khan_cap")), dong, co)

    for g in (pl, slh):
        if not g.co:
            continue
        tren_giay = g.o.get("chung_loai", []) + g.o.get("ma_san_pham", [])
        if not tren_giay:
            co(CAN_XEM, f"{g.ten}: chưa có chủng loại, mã sản phẩm đã kiểm để so model", "Điều 32 khoản 6")
            continue
        if not (m.get("model") or m.get("ma_hang")):
            co(CAN_XEM, f"Phiếu chưa ghi model chào để so với {g.ten.lower()}")
            continue
        k = chung_loai_khop(m.get("model", ""), m.get("ma_hang", ""), tren_giay)
        ghi = ", ".join(tren_giay)
        if k == "dong_may":
            co(CAN_XEM, f"{g.ten} ghi '{ghi}', hàng chào là '{m.get('model')}': xin chủ sở hữu số lưu hành xác nhận"
               " bằng văn bản là cùng một chủng loại", "Điều 29 khoản 1 điểm b")
        elif k == "khac":
            co(CHAN, f"{g.ten} ghi '{ghi}', không thấy model chào '{m.get('model')}'", "Điều 29 khoản 1 điểm b")
        if (h := g["chu_so_huu_thiet_bi"]) and m.get("hang") and not set(_tu(m["hang"])) & set(_tu(h)):
            co(CAN_XEM, f"{g.ten}: chủ sở hữu thiết bị là '{h}', hãng chào là '{m['hang']}'", "Điều 29 khoản 1 điểm b")
        nuoc = {_nuoc(x) for x in g.o.get("nuoc_san_xuat", [])}
        if nuoc and m.get("xuat_xu") and _nuoc(m["xuat_xu"]) not in nuoc:
            co(CAN_XEM, f"{g.ten}: nước sản xuất {', '.join(g.o['nuoc_san_xuat'])}, xuất xứ chào {m['xuat_xu']}",
               "Điều 32 khoản 6 điểm a")
    a, b = pl["chu_so_huu_thiet_bi"], slh["chu_so_huu_thiet_bi"]
    if a and b and not (_gon(a) in _gon(b) or _gon(b) in _gon(a)):
        co(CAN_XEM, f"Chủ sở hữu thiết bị lệch giữa hai giấy: '{a}' và '{b}'")
    if slh["chu_so_huu_so_luu_hanh"]:
        co(THAM_KHAO, f"Chủ sở hữu số lưu hành là {slh['chu_so_huu_so_luu_hanh']}: hàng nhập khẩu phải do đơn vị này hoặc"
           " đơn vị được họ ủy quyền nhập", "Điều 47 khoản 2 điểm a")
    elif slh.co:
        co(CAN_XEM, "Chưa có chủ sở hữu số lưu hành đã kiểm trên giấy", "Điều 21 khoản 2")

    if slh.co:
        tc = m.get("tra_cuu_cong") or {}
        if not (tc.get("ngay") and tc.get("url") and tc.get("ket_qua")):
            co(CAN_XEM, "Chưa tra trên cổng quản lý thiết bị y tế của Bộ Y tế xem số lưu hành có bị thu hồi không", "Điều 38")
        elif tc["ket_qua"] != "con_hieu_luc":
            co(CHAN if tc["ket_qua"] == "thu_hoi" else CAN_XEM,
               f"Tra cổng Bộ Y tế ngày {tc['ngay']}: {tc.get('ghi_chu') or tc['ket_qua']}", "Điều 38")
    _gia(m, co)
    muc = {x["muc"] for x in cos}
    return {**ra, "ket_luan": CHAN if CHAN in muc else CAN_XEM if CAN_XEM in muc else DAT}


def _gia(m: dict, co) -> None:
    g = m.get("gia") or {}
    if not (g.get("niem_yet") and g.get("nguon")):
        co(THAM_KHAO, "Giá niêm yết: chưa có bằng chứng", "Điều 44 khoản 1")
    elif g.get("chao") and g["chao"] > g["niem_yet"]:
        co(CAN_XEM, "Giá chào cao hơn giá niêm yết: xem lại theo Luật Giá (chưa có trong kho luật)", "Điều 44 khoản 1")
    if not g.get("ke_khai"):
        co(THAM_KHAO, "Kê khai giá: chưa có bằng chứng; xem mặt hàng có thuộc danh mục phải kê khai không", "Điều 45")


def _mau_giay(o: tuple[str, ...]) -> dict:
    return {"nguon": "", **{k: {"gia_tri": "", "trang": 1, "quote": ""} for k in o}}


def _mon(ma: str, d: dict, **k) -> dict:
    return {"ma": ma, "ten": d["ten"], "loai_hang": "", "ly_do": "", "model": d.get("model") or "",
            "ma_hang": d.get("ma_hang") or "", "hang": d.get("hang") or "", "xuat_xu": d.get("xuat_xu") or "",
            "nguon_goc": "", "phan_loai": _mau_giay(O_PHAN_LOAI),
            "luu_hanh": {"loai_giay": "", "cap_khan_cap": False, **_mau_giay(O_LUU_HANH)},
            "tra_cuu_cong": {"ngay": "", "url": "", "ket_qua": "", "ghi_chu": ""},
            "gia": {"niem_yet": None, "chao": None, "ke_khai": "", "nguon": ""}, **k}


def chuan_bi(cau_hinh: list[tuple[str, list[dict]]]) -> dict:
    """[(mã phần hoặc model, dòng cấu hình)] → phiếu trống. Phụ kiện cùng hãng máy chính không thành mục riêng."""
    mon = []
    for ma, dong in cau_hinh:
        chinh = [d for d in dong if d["may_chinh"]]
        hang = {_gon(d.get("hang") or "") for d in chinh}
        mon += [_mon(ma, d, loai_hang="tbyt") for d in chinh]
        mon += [_mon(ma, d) for d in dong if not d["may_chinh"] and not _LA_TAI_LIEU.match(d["ten"])
                and d.get("vai_tro") not in _KHONG_XET
                and (_gon(d.get("hang") or "") not in hang if d.get("hang") else d.get("vai_tro") == "mua ngoài")]
    return {"ngay_dong_thau": "", "boc_tach": "", "mon": mon}


def lap_phieu(nguon: list[str | Path], ra: str | Path, conn=None) -> dict:
    """Các file `*-chao-nhap.json` (hoặc cấu hình chuẩn hãng trong CSDL khi `conn`) → ghi phiếu trống vào `ra`."""
    ra = Path(ra)
    if ra.exists():
        return {"loi": [f"{ra} đã có, không ghi đè phiếu đang điền"]}
    chao = [json.loads(Path(f).read_text(encoding="utf-8")) for f in nguon]
    p = chuan_bi([(c["ma_phan"], c["cau_hinh"]) for c in chao] + (tu_csdl(conn) if conn else []))
    if not p["mon"]:
        return {"loi": ["không có máy nào trong cấu hình"]}
    ra.parent.mkdir(parents=True, exist_ok=True)
    ra.write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"loi": [], "file": str(ra), "mon": [f"{m['ma']}: {m['ten']}" for m in p["mon"]]}


def tu_csdl(conn) -> list[tuple[str, list[dict]]]:
    """Cấu hình chuẩn hãng đã khóa, phiên bản mới nhất của từng model."""
    out: dict[str, list[dict]] = {}
    for ma, cha, ten, model, hang, xx, vt, nguon in conn.execute(
            "SELECT ma_phan, parent_id, ten_goc, model, hang, xuat_xu, vai_tro, nguon FROM dong_cau_hinh d WHERE"
            " giai_doan='chuan_hang' AND phien_ban=(SELECT MAX(phien_ban) FROM dong_cau_hinh WHERE giai_doan='chuan_hang'"
            " AND ma_phan=d.ma_phan) ORDER BY id"):
        out.setdefault(ma, []).append({"may_chinh": cha is None, "ten": ten, "model": model, "hang": hang, "xuat_xu": xx,
                                       "vai_tro": vt, "ma_hang": (nguon or "").removeprefix("Mã hàng ")})
    return list(out.items())


_YC = re.compile(r"số lưu hành|đăng ký lưu hành|phân loại|công bố tiêu chuẩn|giấy phép nhập khẩu|niêm yết giá|kê khai giá",
                 re.IGNORECASE)


def yeu_cau_hsmt(goi_dir: str | Path) -> list[dict]:
    """Yêu cầu của HSMT về giấy lưu hành: mỗi HSMT nhận loại giấy khác nhau nên người duyệt phải đọc cùng kết quả."""
    from bid_core.dap_ung import _ket_qua

    return [{"id": y["id"], "nguon": f"{y.get('nguon', '')} [{y['block_id']}]", "quote": y["quote"]}
            for y in _ket_qua(goi_dir)["yeu_cau"] if _YC.search(f"{y['quote']} {y['noi_dung']}")]


def kiem(phieu: str | Path, goi_dir: str | Path | None = None) -> dict:
    """Đọc phiếu, kiểm, ghi `<phiếu>.xlsx` cạnh phiếu. Đường dẫn trong phiếu tính từ thư mục chứa phiếu."""
    phieu = Path(phieu)
    p = json.loads(phieu.read_text(encoding="utf-8"))
    goc = phieu.parent
    dong = _ngay(p.get("ngay_dong_thau") or "")
    if p.get("ngay_dong_thau") and not dong:
        return {"loi": [f"ngay_dong_thau '{p['ngay_dong_thau']}' phải dạng dd/mm/yyyy"]}
    boc = goc / p["boc_tach"] if p.get("boc_tach") else None
    mon = [kiem_mon(m, dong, goc, boc) for m in p["mon"]]
    yc = yeu_cau_hsmt(goi_dir) if goi_dir else []
    f = phieu.with_suffix(".xlsx")
    _xuat(mon, yc, f)
    return {"file": str(f), "ngay_dong_thau": p.get("ngay_dong_thau") or "chưa có", "loi": [],
            "tong_hop": {KET_LUAN[k]: n for k in KET_LUAN if (n := sum(m["ket_luan"] == k for m in mon))},
            "mon": mon, "yeu_cau_hsmt": yc}


def _xuat(mon: list[dict], yc: list[dict], f: Path) -> None:
    from openpyxl import Workbook

    from bid_core.dap_ung import _ve_bang

    mau = {CHAN: "F8CBAD", CAN_XEM: "FFE699", DAT: "E2EFDA"}
    wb = Workbook()
    ws = wb.active
    ws.title = "Tong_hop"
    _ve_bang(ws, (("Phần / model", 20), ("Tên hàng", 40), ("Model chào", 34), ("Hãng", 20), ("Kết quả kiểm", 24),
                  ("Loại", 8), ("Số lưu hành", 16), ("Ngày cấp", 12), ("Chủ sở hữu số lưu hành", 36), ("Chặn", 60),
                  ("Cần xem", 60), ("Người duyệt ghi", 30)),
             [([m["ma"], m["ten"], m["model"], m["hang"], KET_LUAN[m["ket_luan"]], m["loai"], m["so_luu_hanh"],
                m["ngay_cap"], m["chu_so_huu_so_luu_hanh"],
                *("\n".join(f"- {c['noi_dung']}" for c in m["co"] if c["muc"] == k) for k in (CHAN, CAN_XEM)), ""],
               mau.get(m["ket_luan"])) for m in mon])
    _ve_bang(wb.create_sheet("Chi_tiet"), (("Phần / model", 20), ("Tên hàng", 40), ("Mức", 12), ("Nội dung", 90),
                                           ("Căn cứ", 44)),
             [([m["ma"], m["ten"], MUC[c["muc"]], c["noi_dung"], c["can_cu"]], mau.get(c["muc"]))
              for m in mon for c in sorted(m["co"], key=lambda c: list(MUC).index(c["muc"]))])
    if yc:
        _ve_bang(wb.create_sheet("HSMT_yeu_cau"), (("Mã YC", 12), ("Nguyên văn trong HSMT", 100), ("Nguồn", 40)),
                 [([y["id"], y["quote"], y["nguon"]], None) for y in yc])
    wb.save(f)
