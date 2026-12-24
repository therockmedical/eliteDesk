"""Bảng đáp ứng kèm giá trị chào và trạng thái bằng chứng (hạng mục 2.6, spec 3.4.3).

Mỗi yêu cầu kỹ thuật một dòng, dòng nào cũng có trạng thái bằng chứng. Người/LLM chỉ chép giá trị chào và câu nguyên
văn từ tài liệu; code kiểm câu có đúng trên trang đã dẫn (khớp ≥ 0,95), kiểm số trong giá trị chào có trong câu đó,
rồi mới so với ngưỡng (`so_sanh`). Ba điều code không tự kết luận mà để người xác nhận:
- yêu cầu bằng chữ chỉ khớp qua bản dịch (câu của hãng không có đúng từ HSMT dùng);
- đơn vị của giá trị chào không thấy trong câu trích;
- câu chép từ trang ảnh chưa đối chiếu.
Dòng không có bằng chứng không bao giờ "Đáp ứng"; món mua ngoài và cam kết của nhà thầu là việc phải làm, không phải
"Không đáp ứng".
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from bid_core import cau_hinh_chao as chc
from bid_core import doan_catalogue as dcat
from bid_core.extract.chuan_hoa import tra_don_vi
from bid_core.extract.quote import KHONG_KHOP, match_text, norm
from bid_core.so_sanh import CAN_LAM_RO, DAT, KHONG_DAT, so_sanh

CAM_KET = "cam_ket"
BANG_CHUNG = {dcat.CO: "Có (khớp nguyên văn tài liệu)", dcat.DOI_CHIEU: "Có (trang ảnh, đã đối chiếu)",
              dcat.CAN_XEM: "Cần xem (trang ảnh)", dcat.CHUA_DU: "bằng chứng chưa đủ (chỉ có tài liệu NCC)",
              dcat.CHUA_CO: "chưa có bằng chứng", CAM_KET: "Cam kết của nhà thầu (phải lập văn bản)"}
DAP_UNG, KHONG_DAP_UNG, LAM_RO, CHO = "dap_ung", "khong_dap_ung", "can_lam_ro", "cho_xac_nhan"
KET_QUA = {DAP_UNG: "Đáp ứng", KHONG_DAP_UNG: "Không đáp ứng", LAM_RO: "Cần làm rõ", CHO: "Chờ người xác nhận"}
# việc còn lại của dòng, theo thứ tự người duyệt nên xem
VIEC = {"khong_dat": "KHÔNG ĐẠT: đổi model/tùy chọn hoặc hỏi CĐT", "phu_thuoc_may": "Món phụ thuộc máy: xem có bị cài",
        "lam_ro": "Chưa kết luận được: xem lý do", "bang_chung": "Tìm bằng chứng của hãng",
        "xac_nhan": "Xác nhận cách hiểu câu của hãng", "mua_ngoai": "Mua bổ sung: chọn hàng, lấy catalogue",
        "cam_ket": "Lập cam kết", "xong": ""}
_SO = re.compile(r"(?<![^\W\d_])\d+(?:[.,]\d+)*")
# đơn vị viết khác nhau giữa bản dịch và tài liệu tiếng Anh; ngoài bảng này phải có đúng chữ trong câu trích
_DON_VI_ANH = {"µm": ("µm", "μm", "micron"), "°c": ("°c", "degrees c", "℃"), "nhịp/phút": ("beats/min", "bpm", "counts/min"),
               "phút": ("min",), "giờ": ("hour", " h"), "pixel": ("pixel", "dots", " x ", "×"), "tháng": ("month",),
               "mm/giây": ("mm/s",), "kênh": ("channel", "ch"), "độ c": ("°c", "degrees c")}


def _cac_so(cac: list[str]) -> list[set[float]]:
    """Mỗi số → các cách đọc: '3,488' là 3488 (kiểu Anh) hoặc 3,488 (kiểu Việt)."""
    out = []
    for m in cac:
        doc = {float(re.sub(r"[.,]", "", m))} if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", m) else set()
        if len(re.findall(r"[.,]", m)) <= 1:
            doc.add(float(m.replace(",", ".")))
        out.append(doc)
    return out


def _so_la(gia_tri: str, quote: str) -> list[str]:
    """Số có trong giá trị chào mà không có trong câu trích."""
    co = set().union(*_cac_so(re.findall(r"\d+(?:[.,]\d+)*", quote)))  # cả số dính chữ: ISO13485
    cac = _SO.findall(str(gia_tri))
    return [m for m, doc in zip(cac, _cac_so(cac), strict=True) if not doc & co]


def _co_don_vi(don_vi: str | None, quote: str) -> bool:
    if not don_vi or not tra_don_vi(don_vi):
        return True
    q, dv = quote.lower(), don_vi.lower().strip()
    return any(x in q for x in (dv, *_DON_VI_ANH.get(dv, ()), *_DON_VI_ANH.get(tra_don_vi(don_vi)[1], ())))


def kiem_cau(conn, ma_model: str, bc: dict) -> str:
    """Trạng thái của một câu trích {file, trang, quote}: `co`, `da_doi_chieu`, `can_xem`, hoặc `chua_co_bang_chung`."""
    sha = dcat._tai_lieu(conn, {"ma_model": ma_model}, bc.get("file") or "")
    if not sha or not norm(bc.get("quote") or ""):
        return dcat.CHUA_CO
    van_ban = lambda ds: " ".join(vb for _, vb in ds)
    if match_text(bc["quote"], van_ban(dcat._doan_trang(conn, sha, bc["trang"])))[0] != KHONG_KHOP:
        return dcat.CO
    for doan_id, vb in dcat._doan_trang(conn, sha, bc["trang"], "doc_anh"):
        if match_text(bc["quote"], vb)[0] != KHONG_KHOP:
            dc = conn.execute("SELECT 1 FROM kho_doan_doi_chieu WHERE doan_id=?", (doan_id,)).fetchone()
            return dcat.DOI_CHIEU if dc else dcat.CAN_XEM
    return dcat.CAN_XEM if dcat._la_trang_anh(conn, sha, bc["trang"]) else dcat.CHUA_CO


_YEU_DAN = (dcat.CO, dcat.DOI_CHIEU, dcat.CAN_XEM, dcat.CHUA_DU, dcat.CHUA_CO)


def _yeu_nhat(tt: list[str]) -> str:
    return max(tt, key=_YEU_DAN.index) if tt else dcat.CHUA_CO


def _dong(y: dict, **k) -> dict:
    return {**y, "gia_tri_chao": "", "bang_chung": [], "trang_thai": dcat.CHUA_CO, "ket_qua": LAM_RO, "viec": "lam_ro",
            "ly_do": "", "co": [], **k}


def _tu_cau_hinh(y: dict, dong: list[dict]) -> dict:
    """Dòng danh mục/số lượng: đối chiếu với cấu hình chào."""
    hang = [d for d in dong if y["id"] in d["yeu_cau"]]
    if not hang:
        return _dong(y, viec="lam_ro", ly_do="chưa có món nào trong cấu hình chào ứng với dòng này")
    chao = "; ".join(f"{d['ten']}{' ' + d['model'] if d['model'] else ''}: {_sl(d)}" for d in hang)
    ngoai = [d for d in hang if d["vai_tro"] == chc.MUA_NGOAI]
    tt = _yeu_nhat([d["trang_thai"] for d in hang])
    bc = [b for d in hang for b in d["bang_chung"]]
    ghi = "; ".join(d["ghi_chu"] for d in hang if d["ghi_chu"])
    if ngoai:
        cai = any(d["phu_thuoc_may"] for d in ngoai)
        return _dong(y, gia_tri_chao=chao, bang_chung=bc, trang_thai=tt, ket_qua=LAM_RO if cai else CHO,
                     viec="phu_thuoc_may" if cai else "mua_ngoai", ly_do=ghi)
    kq = so_sanh(y, {"gia_tri": str(min(d["so_luong"] for d in hang)), "don_vi": y["don_vi"]})
    if tt not in (dcat.CO, dcat.DOI_CHIEU):
        return _dong(y, gia_tri_chao=chao, bang_chung=bc, trang_thai=tt, viec="bang_chung", ly_do=ghi)
    dat = kq["ket_qua"] == DAT
    if dat and any(d["can_xem"] for d in hang):
        return _dong(y, gia_tri_chao=chao, bang_chung=bc, trang_thai=tt, ket_qua=CHO, viec="xac_nhan", ly_do=ghi)
    return _dong(y, gia_tri_chao=chao, bang_chung=bc, trang_thai=tt, ket_qua=DAP_UNG if dat else LAM_RO,
                 viec="xong" if dat else "lam_ro", ly_do=_noi(kq["ly_do"], ghi))


def _sl(d: dict) -> str:
    return f"{d['so_luong']:g} {d['don_vi']}".strip()


_noi = chc._noi


def _tu_thong_so(conn, ma_model: str, y: dict, x: dict) -> dict:
    gt, dv = str(x.get("gia_tri") or "").strip(), x.get("don_vi")
    hien = " ".join(s for s in (gt, dv) if s) + (f" ({x['dieu_kien_do']})" if x.get("dieu_kien_do") else "")
    nen = {"gia_tri_chao": hien, "ghi_chu": x.get("ghi_chu") or ""}
    if x.get("ncc"):
        return _dong(y, **nen, bang_chung=[f"{x['ncc']} (NCC)"], trang_thai=dcat.CHUA_DU, viec="bang_chung",
                     ly_do=_noi("chỉ có tài liệu NCC", x.get("ghi_chu")))
    cau = x.get("bang_chung") or []
    mo_ta = [f"{b['file']} tr.{b['trang']}: \"{b['quote']}\"" for b in cau]
    tt = _yeu_nhat([kiem_cau(conn, ma_model, b) for b in cau])
    if tt == dcat.CHUA_CO:
        ly_do = "câu trích không có trên trang đã dẫn" if cau else "tài liệu của hãng không ghi"
        return _dong(y, **{**nen, "gia_tri_chao": hien if cau else ""}, bang_chung=mo_ta, viec="bang_chung",
                     ly_do=_noi(ly_do, x.get("ghi_chu")))
    nen.update(bang_chung=mo_ta, trang_thai=tt)
    quote = " ".join(b["quote"] for b in cau)
    if la := _so_la(gt, quote):
        return _dong(y, **nen, ly_do=_noi(f"số {', '.join(la)} trong giá trị chào không có trong câu trích",
                                          x.get("ghi_chu")))
    if y["toan_tu"] is None:
        return _dong(y, **nen, ket_qua=CHO, viec="xac_nhan", ly_do=x.get("ghi_chu") or "")
    kq = so_sanh(y, {"gia_tri": gt, "don_vi": dv, "dieu_kien_do": x.get("dieu_kien_do")})
    nen["co"] = [kq["canh_bao"]] if kq.get("canh_bao") else []
    ly_do = _noi(kq["ly_do"], x.get("ghi_chu"))
    if kq["ket_qua"] == CAN_LAM_RO:
        if y["toan_tu"] == "co" and str(y["gia_tri"] or "").strip().lower() in ("có", ""):  # câu mô tả, không có gì để so
            return _dong(y, **nen, ket_qua=CHO, viec="xac_nhan", ly_do=ly_do)
        return _dong(y, **nen, ly_do=ly_do)
    if tt == dcat.CAN_XEM:
        return _dong(y, **nen, ket_qua=CHO, viec="xac_nhan", ly_do=_noi("câu chép từ trang ảnh", ly_do))
    chu = not _SO.search(str(y["gia_tri"])) or y["toan_tu"] in ("co", "khong")
    if chu and so_sanh(y, {"gia_tri": quote})["ket_qua"] != kq["ket_qua"]:
        return _dong(y, **nen, ket_qua=CHO, viec="xac_nhan", ly_do=_noi("khớp qua bản dịch", x.get("ghi_chu")))
    if not chu and not _co_don_vi(dv, quote):
        return _dong(y, **nen, ket_qua=CHO, viec="xac_nhan", ly_do=_noi(f"đơn vị {dv} không thấy trong câu trích", ly_do))
    if kq["ket_qua"] == KHONG_DAT:
        return _dong(y, **nen, ket_qua=KHONG_DAP_UNG, viec="khong_dat", ly_do=ly_do)
    if x.get("can_xem"):  # người/LLM thấy còn điểm phải xem: không để máy tự ghi "Đáp ứng"
        return _dong(y, **nen, ket_qua=CHO, viec="xac_nhan", ly_do=ly_do)
    return _dong(y, **nen, ket_qua=DAP_UNG, viec="xong", ly_do=ly_do)


def lap(conn, kq: dict, dx: dict) -> dict:
    """Đề xuất đã điền → cấu hình chào + bảng đáp ứng. Có `loi` thì không lập bảng."""
    yc = chc.yeu_cau_cua_phan(kq, dx["ma_phan"])
    if dx.get("dau_van_tay") != chc.dau_van_tay(yc):
        return {"loi": ["yêu cầu của HSMT đã khác lúc lập phiếu: chạy lại `bid chao chuan-bi` rồi điền lại đề xuất"]}
    conn.executescript(dcat.DDL)
    ch = chc.dung(conn, yc, dx)
    theo_id = {y["id"]: y for y in yc}
    ts = {x["yeu_cau"]: x for x in dx.get("thong_so", [])}
    cam_ket = set(dx.get("cam_ket", []))
    mua = {i: d for d in ch["dong"] if d["vai_tro"] == chc.MUA_NGOAI for i in d["thong_so"]}
    ma_ngoai = [i for m in dx.get("mua_ngoai", []) for i in m.get("thong_so", [])]
    loi = ch["loi"] + [f"không có yêu cầu {i}" for i in [*ts, *cam_ket, *ma_ngoai] if i not in theo_id]
    loi += [f"{i}: chỉ yêu cầu chung và dịch vụ, bảo hành mới đáp ứng bằng cam kết" for i in sorted(cam_ket)
            if i in theo_id and theo_id[i]["nhom"] not in ("yeu_cau_chung", "dich_vu_bao_hanh")]
    if loi:
        return {"loi": loi}
    bang = []
    for y in yc:
        i = y["id"]
        if i in ts:
            d = _tu_thong_so(conn, dx["ma_model"], y, ts[i])
        elif i in mua:
            d = _dong(y, gia_tri_chao=f"theo {mua[i]['ten']} sẽ mua", ket_qua=CHO, viec="mua_ngoai",
                      ly_do="chọn hàng đạt ngưỡng này")
        elif i in cam_ket or y["nhom"] == "dich_vu_bao_hanh":
            d = _dong(y, gia_tri_chao="Cam kết: " + y["nguyen_van"].lstrip("-+' "), trang_thai=CAM_KET, ket_qua=CHO, viec="cam_ket")
        elif y["nhom"] == "cau_hinh":
            d = _tu_cau_hinh(y, ch["dong"])
        else:
            d = _dong(y, viec="bang_chung", ly_do="chưa ai tìm giá trị chào cho dòng này")
        if y["needs_review"]:
            d["co"] = [*d["co"], "dòng yêu cầu này của HSMT còn chờ duyệt"]
        bang.append(d)
    return {"ma_tbmt": kq["ma_tbmt"], "ma_phan": dx["ma_phan"], "ma_model": dx["ma_model"], "cau_hinh": ch["dong"],
            "bo": ch["bo"], "phu_thuoc": ch["phu_thuoc"], "dap_ung": bang,
            "khac_ban_khoa": chc.khac_ban_khoa(conn, kq["ma_tbmt"], dx["ma_phan"], ch["dong"]),
            "tong_hop": {"so_dong": len(bang), "ket_qua": _dem(bang, "ket_qua", KET_QUA),
                         "bang_chung": _dem(bang, "trang_thai", BANG_CHUNG), "viec": _dem(bang, "viec", VIEC)},
            "loi": []}


def _dem(bang: list[dict], k: str, nhan: dict) -> dict[str, int]:
    return {x: n for x in nhan if (n := sum(d[k] == x for d in bang))}


# ---------------------------------------------------------------- xuất bảng

_MAU = {"khong_dat": "F8CBAD", "phu_thuoc_may": "F8CBAD", "lam_ro": "FFE699", "bang_chung": "FFE699",
        "xac_nhan": "DDEBF7", "mua_ngoai": "E4DFEC", "cam_ket": "F2F2F2"}
_COT_DU = (("STT", 6), ("Mã YC", 12), ("Nhóm / bộ phận", 24), ("Yêu cầu nguyên văn (E-HSMT)", 46),
           ("Giá trị chào", 36), ("Kết quả", 16), ("Việc còn lại", 28), ("Lý do / ghi chú", 46),
           ("Bằng chứng (file, trang, câu nguyên văn)", 60), ("Trạng thái bằng chứng", 24), ("Cờ", 30),
           ("Vị trí trong HSDT", 16), ("Nguồn trong HSMT", 30), ("Quyết định của người duyệt", 28))


def _hang(stt: int, d: dict) -> list:
    return [stt, d["id"], d["bo_phan"], d["nguyen_van"], d["gia_tri_chao"], KET_QUA[d["ket_qua"]], VIEC[d["viec"]],
            d["ly_do"], "\n".join(d["bang_chung"]), BANG_CHUNG[d["trang_thai"]], "; ".join(d["co"]), "",
            f"{d['nguon']} [{d['block_id']}]", ""]


def _ve_bang(ws, cot, hang: list[tuple[list, str | None]]) -> None:
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    ws.append([t for t, _ in cot])
    for i, (_, rong) in enumerate(cot, 1):
        c = ws.cell(row=1, column=i)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F4E78")
        ws.column_dimensions[get_column_letter(i)].width = rong
    for h, mau in hang:
        ws.append(h)
        if mau:
            for c in ws[ws.max_row]:
                c.fill = PatternFill("solid", fgColor=mau)
    for r in ws.iter_rows():
        for c in r:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def xuat(r: dict, thu_muc: str | Path) -> dict[str, str]:
    """Ghi `<IB>-<phần>-chao-nhap.xlsx` (sheet CauHinh_Chao khóa được bằng `bid cau-hinh-khoa`) và file JSON."""
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Can_xem"
    bang = list(enumerate(r["dap_ung"], 1))
    thu_tu = [v for v in VIEC if v not in ("cam_ket", "xong")]
    can = sorted((x for x in bang if x[1]["viec"] in thu_tu), key=lambda x: thu_tu.index(x[1]["viec"]))
    _ve_bang(ws, _COT_DU, [(_hang(i, d), _MAU.get(d["viec"])) for i, d in can])
    _ve_bang(wb.create_sheet("Dap_ung"), _COT_DU, [(_hang(i, d), _MAU.get(d["viec"])) for i, d in bang])
    # 12 cột đầu đúng thứ tự `cau_hinh.COT`; cột thêm ở sau không vào mã băm
    _ve_bang(wb.create_sheet("CauHinh_Chao"), (
        ("Mã phần", 14), ("Cấp", 6), ("Vai trò", 20), ("Tên hàng hóa", 40), ("Hãng", 18), ("Model", 24),
        ("Xuất xứ", 12), ("SL", 6), ("ĐVT", 8), ("Đáp ứng yêu cầu (mã YC)", 20), ("Bằng chứng", 50), ("Ghi chú", 60),
        ("Trạng thái bằng chứng", 26), ("Xác nhận (người duyệt)", 22)), [
        ([r["ma_phan"], 0 if d["may_chinh"] else 1, d["vai_tro"], d["ten"], d["hang"], d["model"], d["xuat_xu"],
          d["so_luong"], d["don_vi"], ", ".join(d["yeu_cau"]), "; ".join(d["bang_chung"]), d["ghi_chu"],
          BANG_CHUNG[d["trang_thai"]], ""],
         _MAU["phu_thuoc_may"] if d["phu_thuoc_may"] else _MAU["mua_ngoai"] if d["vai_tro"] == chc.MUA_NGOAI else None)
        for d in sorted(r["cau_hinh"], key=lambda d: not d["may_chinh"])])
    khac = r["khac_ban_khoa"]
    luat = [(["Luật phụ thuộc (" + ("bản nháp" if any(n["trang_thai"] == "nhap" for n in r["phu_thuoc"]["nhom"])
                                    else "đã duyệt") + ")", f"{t['id']} [{t['muc']}] {t['noi_dung']}",
              _noi(t["can_cu"], t.get("luu_y"))], None) for t in r["phu_thuoc"]["thieu"]]
    _ve_bang(wb.create_sheet("Khac_chuan_hang"), (("Loại", 30), ("Nội dung", 70), ("Lý do", 70)), [
        *[(["Bỏ so với chuẩn hãng", f"{b['ten']} {b['model']}".strip(), b["ly_do"]], None) for b in r["bo"]],
        *[([d["delta"], f"{d['ten']} {d['model']}".strip(), d["ghi_chu"]], None) for d in r["cau_hinh"]
          if d["delta"] in ("Thêm so với chuẩn hãng", "Mua ngoài")], *luat,
        *[([f"{nhan} (bản khóa v{khac['phien_ban']})", x, "so theo mã model; dòng không có mã phải trùng tên"], None)
          for k, nhan in (("them", "Bản nháp có, bản khóa không thấy"), ("bot", "Bản khóa có, bản nháp không thấy"),
                          ("doi_so_luong", "Đổi số lượng")) for x in khac.get(k, [])]])
    thu_muc = Path(thu_muc)
    thu_muc.mkdir(parents=True, exist_ok=True)
    goc = thu_muc / f"{r['ma_tbmt']}-{r['ma_phan']}-chao-nhap"
    wb.save(f"{goc}.xlsx")
    Path(f"{goc}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"xlsx": f"{goc}.xlsx", "json": f"{goc}.json"}


def dien_mau(r: dict) -> dict[str, tuple[str, str]]:
    """{block_id: (giá trị chào, bằng chứng)} để điền mẫu bảng đáp ứng của HSMT; chỗ chưa xong ghi rõ trong ô."""
    out: dict[str, tuple[list, list]] = {}
    for d in r["dap_ung"]:
        gt, bc = out.setdefault(d["block_id"], ([], []))
        chua = "" if d["viec"] == "xong" else f" [{VIEC[d['viec']]}]"
        gt.append((d["gia_tri_chao"] or "(chưa có)") + chua)
        nguon = [re.sub(r': ".*', "", b, flags=re.DOTALL) for b in d["bang_chung"]]
        bc += [x for x in (nguon or [BANG_CHUNG[d["trang_thai"]]]) if x not in bc]
    return {k: ("; ".join(dict.fromkeys(gt)), "; ".join(bc)) for k, (gt, bc) in out.items()}


# ---------------------------------------------------------------- chạy cho một gói


def _ket_qua(goi_dir: str | Path) -> dict:
    from bid_core.extract.goi import parsed_dir_of

    return json.loads((parsed_dir_of(goi_dir) / "extract" / "ket_qua.json").read_text(encoding="utf-8"))


def chuan_bi_goi(conn, goi_dir: str | Path, ma_phan: str, ma_model: str, ra: str | Path | None = None) -> dict:
    """Ghi phiếu việc `<phần>-phieu.json`; trả đường dẫn và số dòng (phiếu dài, đọc từ file)."""
    kq = _ket_qua(goi_dir)
    p = chc.chuan_bi(conn, kq, ma_phan, ma_model)
    if p.get("loi"):
        return p
    f = _thu_muc(kq, ra) / f"{ma_phan}-phieu.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(p, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"phieu": str(f), "dau_van_tay": p["dau_van_tay"], "so_yeu_cau": len(p["yeu_cau"]),
            "so_dong_chuan_hang": len(p["cau_hinh_chuan"]), "loi": []}


def dung_goi(conn, goi_dir: str | Path, de_xuat: str | Path, ra: str | Path | None = None) -> dict:
    """Đề xuất → bảng nháp (xlsx, json) và mẫu bảng đáp ứng của HSMT đã điền (nếu HSMT có mẫu)."""
    from bid_core.extract import tim_mau_dap_ung, xuat_mau_hsmt
    from bid_core.extract.goi import load_goi

    kq = _ket_qua(goi_dir)
    r = lap(conn, kq, json.loads(Path(de_xuat).read_text(encoding="utf-8")))
    if r["loi"]:
        return r
    out = _thu_muc(kq, ra)
    file = xuat(r, out)
    goi = load_goi(goi_dir)
    if mau := tim_mau_dap_ung(goi):
        file["mau_hsmt"] = [str(p) for p in xuat_mau_hsmt(goi, kq, mau, out, dien_mau(r), r["ma_phan"])]
    return {**r["tong_hop"], "khac_ban_khoa": r["khac_ban_khoa"], "luat_thieu": [t["id"] for t in r["phu_thuoc"]["thieu"]],
            "file": file, "loi": []}


def _thu_muc(kq: dict, ra: str | Path | None) -> Path:
    from bid_core.paths import bid_home

    return Path(ra) if ra else bid_home() / "data" / "cau-hinh" / kq["ma_tbmt"]
