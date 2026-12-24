"""So thông số chào với yêu cầu HSMT theo toán tử, đơn vị và điều kiện đo (hạng mục 2.4).

Kết quả: `dat` / `khong_dat` / `can_lam_ro`, luôn kèm lý do. Code chỉ kết luận khi giá trị chào nằm trọn trong hoặc
trọn ngoài ngưỡng; giao một phần, khác đại lượng, thiếu đơn vị hay thiếu điều kiện đo đều là `can_lam_ro`.
Ngoại lệ người dùng chốt 23/12/2026: xem `_vuot_nguong`, `_ngay_ra_thang`, `_NGUON_DIEN`, `_lech_kich_thuoc` và
`trong_khoang` (dải của hãng lọt ra ngoài khoảng yêu cầu là `khong_dat`).
Giá trị chữ chỉ được `dat` khi có đúng từ yêu cầu, không tự kết luận `khong_dat` ("tương đương" do người xét).
"""

from __future__ import annotations

import math
import re
import unicodedata

from bid_core.extract.chuan_hoa import _cap_so_don_vi, _khoa, chuan_hoa, doc_so, hien_thi, tra_don_vi

DAT, KHONG_DAT, CAN_LAM_RO = "dat", "khong_dat", "can_lam_ro"
VC = math.inf
_SAI_SO = re.compile(r"(?:±|\+\s*/\s*-)\s*(\d+(?:[.,]\d+)?)\s*(%|[^\d\s,;()]+)?")
_PHU_DINH = re.compile(r"(?<!\w)(không|chưa|no|not|without|none)(?!\w)")
_TUY_CHON = re.compile(r"(?<!\w)(tùy chọn|tuỳ chọn|option|optional)(?!\w)")
_CAN_TREN = re.compile(r"^(lên đến|lên tới|đến|tới|up to)\s+", re.IGNORECASE)
_TOI_DA = re.compile(r"^(tối đa|max\.?|maximum)\s*:?\s*", re.IGNORECASE)
_KHOANG = re.compile(r"^(khoảng|xấp xỉ|approx\.?|approximately|about|~|≈)\s*(?=\d)", re.IGNORECASE)
_NGUON_DIEN = re.compile(r"(?<!\w)nguồn(?!\w)", re.IGNORECASE)
_DAU = {"≥": ">=", ">=": ">=", "≤": "<=", "<=": "<=", ">": ">", "<": "<"}


def _gon(s) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(s or ""))).strip()


def _chu(s) -> str:
    return _gon(s).lower()


def _co_tu(tu: str, van_ban: str) -> bool:
    return re.search(r"(?<!\w)" + re.escape(_chu(tu)) + r"(?!\w)", van_ban) is not None


def _kq(ket_qua: str, ly_do: str) -> dict:
    return {"ket_qua": ket_qua, "ly_do": ly_do}


def _sai_so(s: str) -> tuple[float, str | None] | None:
    """'200 ±10mm' → (10, 'mm'); 'sai số ±5%' → (5, '%'). Giá trị chỉ là '±5' thì không phải sai số của một mức."""
    m = _SAI_SO.search(s)
    return (doc_so(m[1]), m[2]) if m else None


def _quy_sai_so(ss: tuple[float, str | None] | None, don_vi: str | None, x: dict) -> tuple | None | bool:
    """Sai số về đơn vị chuẩn của giá trị `x`; False nếu không biết sai số theo đơn vị nào ("2 m ±10")."""
    if ss is None or ss[1] == "%" or x["dai_luong"] is None:
        return ss
    t = tra_don_vi(ss[1]) or tra_don_vi(don_vi)  # "±10 khi tải": chữ sau số không phải đơn vị
    if t and (t[0] == x["dai_luong"] or (t[0], x["dai_luong"]) == ("do_cap", "nhiet_do")):
        return ss[0] * t[2], None
    return False


def _bien(v: float, ss: tuple[float, str | None] | None) -> float:
    """Độ rộng sai số (đã qua `_quy_sai_so`) quanh `v`."""
    if ss is None:
        return 0.0
    return abs(v) * ss[0] / 100 if ss[1] == "%" else ss[0]


def _nam_trong(x: tuple, y: tuple) -> bool | None:
    """Khoảng chào `x` so với khoảng yêu cầu `y`, mỗi khoảng là (min, max, hở_min, hở_max).
    True: nằm trọn trong; False: nằm trọn ngoài; None: giao một phần."""
    eps = 1e-7 * max([abs(v) for v in (*x[:2], *y[:2]) if v not in (VC, -VC)] or [1])
    trong_duoi = x[0] > y[0] + eps or (abs(x[0] - y[0]) <= eps and (x[2] or not y[2])) or y[0] == -VC
    trong_tren = x[1] < y[1] - eps or (abs(x[1] - y[1]) <= eps and (x[3] or not y[3])) or y[1] == VC
    if trong_duoi and trong_tren:
        return True
    ngoai = (x[1] < y[0] - eps or x[0] > y[1] + eps or (abs(x[1] - y[0]) <= eps and (x[3] or y[2]))
             or (abs(x[0] - y[1]) <= eps and (x[2] or y[3])))
    return False if ngoai else None


def _khoang(tt: str, lo: float, hi: float) -> tuple:
    """Miền giá trị ứng với một mức kèm toán tử."""
    return {">=": (lo, VC, False, False), ">": (lo, VC, True, False), "<=": (-VC, hi, False, False),
            "<": (-VC, hi, False, True)}.get(tt, (lo, hi, False, False))


def _lech_kich_thuoc(cap: list[tuple[float, float]], a: dict, b: dict) -> dict | None:
    """HSMT ghi một kích thước, dung tích, khối lượng (`=`) không kèm sai số mà hãng ghi số khác: đạt, luôn kèm
    cảnh báo, không đặt mức sai số. Đại lượng khác (220 V, 50 Hz, số lượng) không áp dụng. `cap`: (chào, yêu cầu)."""
    if a["dai_luong"] not in ("chieu_dai", "the_tich", "khoi_luong") or not all(v for _, v in cap):
        return None
    lech = ", ".join(f"{(u - v) / v * 100:+.1f}%" for u, v in cap).replace(".", ",")
    kq = _ket_luan(True, a, b)
    return {**kq, "canh_bao": f"HSMT không cho sai số mà hãng ghi khác ({kq['ly_do']}; lệch {lech}): "
                              "chủ đầu tư có thể chấm không đạt"}


def _ngay_ra_thang(a: dict, b: dict) -> None:
    """Một bên ghi tháng/năm, bên kia ghi ngày: 365 ngày = 12 tháng (người dùng chốt 23/12/2026).
    Chỉ đổi số ngày chia hết cho 365; số khác giữ nguyên để người xét."""
    for x, y in ((a, b), (b, a)):
        muc = [v for v in (x["min"], x["max"]) if v is not None]
        if (x["dai_luong"], y["dai_luong"]) == ("thoi_gian", "thoi_han") and muc and not x["danh_sach"] and all(
                v > 0 and v % (365 * 24) == 0 for v in muc):
            x.update({k: x[k] / (365 * 24) * 12 for k in ("min", "max") if x[k] is not None},
                     dai_luong="thoi_han", don_vi=y["don_vi"])


def _cung_don_vi(a: dict, b: dict, dv_a: str | None, dv_b: str | None) -> str | None:
    """None nếu so được; ngược lại là lý do."""
    if a["dai_luong"] and b["dai_luong"]:
        if a["dai_luong"] != b["dai_luong"]:
            return f"khác đại lượng ({a['don_vi']} và {b['don_vi']})"
        dem = [{"chiếc": "cái"}.get(x["don_vi"], x["don_vi"]) for x in (a, b)]
        return None if dem[0] == dem[1] else f"khác đơn vị đếm ({a['don_vi']} và {b['don_vi']})"
    if "khong_ro_don_vi" in (a["trang_thai"], b["trang_thai"]):
        return None if dv_a and dv_b and _khoa(dv_a) == _khoa(dv_b) else "đơn vị chưa chuẩn hóa được"
    vat_ly = next((x for x in (a, b) if x["dai_luong"] not in (None, "dem")), None)
    return f"một bên không ghi đơn vị (bên kia là {vat_ly['don_vi']})" if vat_ly else None


def _dieu_kien(yc: str, chao: str) -> str | None:
    if not yc or yc.startswith("tùy thuộc"):
        return None
    if not chao:
        return f"tài liệu hãng không ghi điều kiện đo (HSMT: {yc})"
    return None if _khoa(yc) == _khoa(chao) else f"điều kiện đo khác nhau (HSMT: {yc}; hãng: {chao})"


def _so_chu(yc: dict, chao: str) -> dict:
    tt, gt = yc["toan_tu"], _chu(yc["gia_tri"])
    phu_dinh, tuy_chon = _PHU_DINH.search(chao), _TUY_CHON.search(chao)
    if tuy_chon:
        return _kq(CAN_LAM_RO, "hãng ghi là tùy chọn: phải đưa vào cấu hình chào")
    if tt == "khong":
        if chao in ("không", "no") or (phu_dinh and all(_co_tu(t, chao) for ds in _nhom(gt, tt) for t in ds)):
            return _kq(DAT, "hãng ghi không có")
        return _kq(KHONG_DAT, "hãng ghi có") if chao in ("có", "yes") else _kq(CAN_LAM_RO, "người xét")
    if tt == "co" and gt in ("có", "") and not phu_dinh:
        return _kq(DAT, "hãng ghi có") if chao in ("có", "yes") else _kq(CAN_LAM_RO, "người xét mô tả của hãng")
    if tt == "co" and chao in ("không", "no"):
        return _kq(KHONG_DAT, "hãng ghi không có")
    nhom = _nhom(gt, tt)
    thay = [t for ds in nhom for t in ds if _co_tu(t, chao)]
    con_lai = chao
    for t in thay:
        con_lai = re.sub(r"(?<!\w)" + re.escape(t) + r"(?!\w)", " ", con_lai)
    if _PHU_DINH.search(con_lai):  # "chưa có CE"; "thép không gỉ" thì chữ "không" nằm trong từ yêu cầu
        return _kq(CAN_LAM_RO, "câu của hãng có ý phủ định")
    thieu = [" hoặc ".join(ds) for ds in nhom if not any(t in thay for t in ds)]
    if nhom and not thieu:
        return _kq(DAT, f"tài liệu có: {', '.join(thay)}")
    return _kq(CAN_LAM_RO, f"chưa thấy trong giá trị chào: {', '.join(thieu)}" if nhom else "người xét")


def _nhom(gt: str, tt: str) -> list[list[str]]:
    """Danh sách chữ → các nhóm phải có đủ, mỗi nhóm cần một: 'LAN, USB/RS232' → [[lan], [usb, rs232]].
    `thuoc_danh_sach` có 'hoặc' hay '/' thì cả danh sách là một nhóm."""
    gt = re.sub(r"(?<=\d)\s*[^\W\d]+/", lambda m: m[0].replace("/", "\0"), gt)  # "12 mS/cm" là đơn vị
    gt = re.sub(r"[^\W\d]+/[^\W\d]+", lambda m: m[0].replace("/", "\0") if tra_don_vi(m[0]) else m[0], gt)
    nhom = [[t.replace("\0", "/") for x in re.split(r"\s+hoặc\s+|/", p) if re.search(r"\w", t := x.strip(" ()."))
             and not t.endswith("tương đương")] for p in re.split(r";|,\s+|\s+và\s+", gt)]
    nhom = [ds for ds in nhom if ds]
    if tt == "thuoc_danh_sach" and re.search(r"\s+hoặc\s+|/", gt):
        return [[t for ds in nhom for t in ds]] if nhom else []
    return nhom


def _vuot_nguong(yc: dict, chao: dict, s: str) -> dict | None:
    """Hãng ghi 'khoảng X' hay 'lên đến X', yêu cầu là mức tối thiểu: lấy X để so, X phải lớn hơn hẳn ngưỡng
    (người dùng chốt 23/12/2026). Đúng ngay ngưỡng hoặc thấp hơn thì trả None."""
    if yc["toan_tu"] not in (">=", ">"):
        return None
    nguong = re.sub(r"^\s*(?:≥|>=|>)\s*", "", str(yc["gia_tri"]))
    kq = _so_mot({**yc, "toan_tu": ">", "gia_tri": nguong}, chao, s)
    return kq if kq["ket_qua"] == DAT else None


def _tach_hoac(yc: dict, gt: str) -> list[dict]:
    """'≤ 2 nhịp/phút hoặc 1%' → hai yêu cầu. Nhánh không ghi dấu thì theo nhánh trước; nhánh không ghi đơn vị thì
    theo cột đơn vị."""
    out, tt = [], yc["toan_tu"]
    for p in re.split(r"\s+hoặc\s+", gt):
        if m := re.match(r"\s*(≥|≤|>=|<=|>|<)\s*", p):
            tt, p = _DAU[m[1]], p[m.end():]
        out.append({**yc, "toan_tu": tt, "gia_tri": p,
                    "don_vi": None if any(c[1] for c in _cap_so_don_vi(p)) else yc.get("don_vi")})
    return out


def _so_mot(yc: dict, chao: dict, gt_chao: str) -> dict:
    tt, gt_yc, dv_yc, dv_ch = yc["toan_tu"], str(yc["gia_tri"]), yc.get("don_vi"), chao.get("don_vi")
    s = gt_chao
    tt_ch = "="
    if (m := _KHOANG.match(s) or _CAN_TREN.match(s)) and (kq := _vuot_nguong(yc, chao, s[m.end():])):
        return _kq(DAT, f"{kq['ly_do']} (hãng ghi '{m[1]}')")
    if m := _KHOANG.match(s):
        return _kq(CAN_LAM_RO, f"hãng ghi '{m[1]}', không phải mức bảo đảm")
    if m := _TOI_DA.match(s):
        s = s[m.end():]
        if not re.search(r"tối đa|max|lớn nhất", _chu(yc.get("tham_so"))):
            tt_ch = "<="
    if m := _CAN_TREN.match(s):
        s, tt_ch = s[m.end():], "<="
    if m := re.match(r"(≥|≤|>=|<=|>|<)\s*(?!.*(?:≥|≤|>|<))", s):
        s, tt_ch = s[m.end():], _DAU[m[1]]
    a = chuan_hoa(tt, gt_yc, dv_yc, yc.get("tham_so") or "")
    b = chuan_hoa(tt_ch, s, dv_ch, yc.get("tham_so") or "")
    tt = a["toan_tu"]
    doc_duoc = ("so", "danh_sach", "kich_thuoc", "khong_ro_don_vi")
    if a["trang_thai"] not in doc_duoc or b["trang_thai"] not in doc_duoc:
        return _kq(CAN_LAM_RO, "không đọc được thành số để so")
    _ngay_ra_thang(a, b)
    if ly_do := _cung_don_vi(a, b, dv_yc, dv_ch):
        return _kq(CAN_LAM_RO, ly_do)

    # sai số cho phép: trong giá trị ("200 ±10mm") hoặc ở điều kiện đo ("sai số ±5%"); "±5" đứng một mình là mức
    ss_yc = (_sai_so(gt_yc) if re.match(r"\s*\d", gt_yc) else None) or _sai_so(_chu(yc.get("dieu_kien_do")))
    ss_ch = _sai_so(s) if re.match(r"\s*\d", s) else None
    ss_yc, ss_ch = _quy_sai_so(ss_yc, dv_yc, a), _quy_sai_so(ss_ch, dv_ch, b)
    if ss_yc is False or ss_ch is False:
        return _kq(CAN_LAM_RO, "không rõ đơn vị của sai số")
    if a["trang_thai"] == "kich_thuoc" or b["trang_thai"] == "kich_thuoc":
        x, y = b["danh_sach"] or [], a["danh_sach"] or []
        if len(x) != len(y):
            return _kq(CAN_LAM_RO, "hai bên ghi số chiều khác nhau")
        ket = []
        for u, v in zip(x, y, strict=True):
            e = _bien(v, ss_yc) if tt == "=" else 0.0
            ket.append(_nam_trong((u, u, False, False), _khoang(tt, v - e, v + e)))
        if tt == "=" and not ss_yc and not all(ket) and (kq := _lech_kich_thuoc(list(zip(x, y, strict=True)), a, b)):
            return kq
        return _ket_luan(all(ket), a, b)
    if a["trang_thai"] == "danh_sach":
        if tt not in ("thuoc_danh_sach", "="):
            return _kq(CAN_LAM_RO, "yêu cầu có nhiều giá trị, cần tách dòng")
        co = b["danh_sach"] if b["trang_thai"] == "danh_sach" else [b["min"]] if b["min"] == b["max"] else None
        if co is None:
            return _kq(CAN_LAM_RO, "hãng ghi một dải, chưa rõ có đúng các mức yêu cầu")
        thieu = [v for v in a["danh_sach"] if not any(math.isclose(v, u, rel_tol=1e-7) for u in co)]
        mot = re.search(r"\shoặc\s|\d\s*/\s*\d", gt_yc, re.IGNORECASE)
        return _ket_luan(len(thieu) < len(a["danh_sach"]) if mot else not thieu, a, b)
    if b["trang_thai"] == "danh_sach" or b["danh_sach"] or a["danh_sach"]:
        return _kq(CAN_LAM_RO, "hãng ghi nhiều giá trị, cần chọn đúng giá trị để so")

    lo, hi = (a["min"] if a["min"] is not None else a["max"]), (a["max"] if a["max"] is not None else a["min"])
    x_lo, x_hi = (b["min"] if b["min"] is not None else b["max"]), (b["max"] if b["max"] is not None else b["min"])
    if ss_yc and tt not in ("=", "thuoc_danh_sach", "bao_phu", "trong_khoang"):
        return _kq(CAN_LAM_RO, "yêu cầu vừa có ngưỡng vừa có sai số")
    if tt == "bao_phu":
        if tt_ch != "=":
            return _kq(CAN_LAM_RO, "hãng chỉ ghi một đầu của dải")
        lo, hi = lo + _bien(lo, ss_yc), hi - _bien(hi, ss_yc)
        if x_lo == x_hi and lo < hi:
            trong = _nam_trong((x_lo, x_hi, False, False), (lo, hi, False, False))
            if trong and a["dai_luong"] == "dien_ap" and _NGUON_DIEN.search(_chu(yc.get("tham_so"))):
                return _ket_luan(True, a, b)
            return _kq(CAN_LAM_RO, "hãng chỉ ghi một mức nằm trong dải") if trong else _ket_luan(False, a, b)
        # sai số của hãng có thể nới hoặc thu hẹp dải: chỉ kết luận khi hai cách hiểu cho cùng kết quả
        e_lo, e_hi = _bien(x_lo, ss_ch), _bien(x_hi, ss_ch)
        phu = {_nam_trong((lo, hi, False, False), (x_lo - k * e_lo, x_hi + k * e_hi, False, False)) is True
               for k in (1, -1)}
        if len(phu) > 1:
            return _kq(CAN_LAM_RO, "phủ được dải yêu cầu hay không tùy cách hiểu sai số hãng ghi")
        return _ket_luan(phu.pop(), a, b)
    y = _khoang(tt, lo - _bien(lo, ss_yc), hi + _bien(hi, ss_yc))
    x = _khoang(tt_ch, x_lo - _bien(x_lo, ss_ch), x_hi + _bien(x_hi, ss_ch))
    trong = _nam_trong(x, y)
    if not trong and tt == tt_ch == "=" and not ss_yc and lo == hi and x_lo == x_hi and (
            kq := _lech_kich_thuoc([(x_lo, lo)], a, b)):
        return kq
    if trong is None and tt == "trong_khoang" and tt_ch == "=" and not ss_ch:
        return _ket_luan(False, a, b)
    if trong is None and tt == tt_ch == "=" and lo == hi and a["dai_luong"] == "dien_ap" and _NGUON_DIEN.search(
            _chu(yc.get("tham_so"))):
        return _ket_luan(True, a, b)  # HSMT cần 220 V, máy dùng được 100–240 V
    if trong is None:
        return _kq(CAN_LAM_RO, "giá trị hãng ghi chỉ đạt một phần khoảng yêu cầu")
    return _ket_luan(trong, a, b)


def _ket_luan(dat: bool, a: dict, b: dict) -> dict:
    return _kq(DAT if dat else KHONG_DAT, f"yêu cầu {hien_thi(a)}; chào {hien_thi(b)}")


def so_sanh(yc: dict, chao: dict) -> dict:
    """So một thông số. `yc`: {tham_so, toan_tu, gia_tri, don_vi, dieu_kien_do} như dòng trích từ HSMT;
    `chao`: {gia_tri, don_vi?, dieu_kien_do?} chép từ tài liệu. Trả {ket_qua, ly_do} và
    `canh_bao` khi đạt nhưng người xét phải xem."""
    gt = _chu(chao.get("gia_tri"))
    if not gt:
        return _kq(CAN_LAM_RO, "chưa có bằng chứng")
    gt_yc = _chu(yc["gia_tri"])
    c = chuan_hoa(yc["toan_tu"], gt_yc, yc.get("don_vi"), yc.get("tham_so") or "")
    if yc["toan_tu"] in ("co", "khong") or c["trang_thai"] == "chu" or (
            yc["toan_tu"] == "thuoc_danh_sach" and c["trang_thai"] not in ("so", "danh_sach", "kich_thuoc", "hoac")):
        kq = _so_chu(yc, gt)
    elif c["trang_thai"] == "hoac":
        # hai phương án ngang nhau: đạt một là đạt; không phương án nào đạt mà còn chỗ chưa rõ thì cần làm rõ
        phan = [_so_mot(nhanh, chao, _gon(chao["gia_tri"])) for nhanh in _tach_hoac(yc, gt_yc)]
        kq = next(p for k in (DAT, CAN_LAM_RO, KHONG_DAT) for p in phan if p["ket_qua"] == k)
    else:
        kq = _so_mot(yc, chao, _gon(chao["gia_tri"]))
    dk_yc, dk_ch = _chu(yc.get("dieu_kien_do")), _chu(chao.get("dieu_kien_do"))
    ly_do = _dieu_kien(*(re.sub(r"(sai số\s*)?(±|\+\s*/\s*-)\s*[\d.,]+\s*[^\s,;()]*", "", x).strip(" ,;()")
                         for x in (dk_yc, dk_ch)))
    if ly_do and kq["ket_qua"] != CAN_LAM_RO:
        return _kq(CAN_LAM_RO, ly_do)
    if dk_ch and not dk_yc:
        kq["ly_do"] += f"; hãng ghi điều kiện: {dk_ch}"
    return kq
