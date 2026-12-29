"""Lập E-HSDT bản nháp (giai đoạn 3): yêu cầu → tài liệu nộp, khoảng trống, dữ liệu webform, gói nộp.

Đầu vào là kế hoạch hồ sơ (JSON do người/LLM viết theo danh mục E-HSDT của HSMT, cách điền: skill `hsdt-draft`), kết quả
trích yêu cầu và bảng đáp ứng (`bid chao dung`). Code kiểm: mọi yêu cầu đều được xếp vào một tài liệu, một dòng webform
hoặc nêu lý do không áp dụng; số dẫn từ HSMT phải có trong khối đã dẫn. Tài liệu chưa có file thì trạng thái là "Còn
thiếu", kể cả khi người dùng bảo tạm coi là đủ: giả định ghi ở cột riêng, không thành bằng chứng.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from bid_core import boc_tach, goi_nop, nang_luc
from bid_core import dap_ung as du
from bid_core.extract.checklist import tang_cua
from bid_core.extract.goi import GoiDaParse, load_goi

THIEU, CAN_XEM, NHAP, CO, WEBFORM = "thieu", "can_xem", "ban_nhap", "co", "webform"
TRANG_THAI = {THIEU: "Còn thiếu", CAN_XEM: "Có file, cần xem lại", NHAP: "Bản nháp, chờ điền và ký", CO: "Có file",
              WEBFORM: "Kê khai trên webform"}
_DUOC = "Được bổ sung"
_HAN_CHE = "Hạn chế: chỉ giải thích, không đổi nội dung cơ bản của E-HSDT"
_KHONG = "Coi như không: phải đúng ngay khi nộp"
_K12 = "Điều 30 khoản 1, 2 NĐ 214/2025/NĐ-CP"
_K3 = "Điều 30 khoản 3 NĐ 214/2025/NĐ-CP"
# loại tài liệu → (khắc phục được qua làm rõ?, căn cứ). Là cờ để xếp thứ tự việc, không phải kết luận.
LAM_RO = {"tu_cach_hop_le": (_DUOC, _K12), "hop_dong_tuong_tu": (_DUOC, _K12), "nang_luc_san_xuat": (_DUOC, _K12),
          "tai_chinh": (_DUOC, _K12), "thue": (_DUOC, _K12), "nhan_su": (_DUOC, _K12), "thiet_bi": (_DUOC, _K12),
          "hang_hoa": (_HAN_CHE, _K3), "ky_thuat": (_HAN_CHE, _K3),
          "bao_dam_du_thau": (_KHONG, _K3), "don_va_gia": (_KHONG, _K3)}
CAN_DIEN = "[cần điền]"
_MAU_TT = {THIEU: "F8CBAD", CAN_XEM: "FFE699", NHAP: "DDEBF7", CO: "E2EFDA", "": "F8CBAD"}


def _goc(yc: str) -> str:
    return yc.split(".")[0]


def kiem_ke_hoach(kh: dict, goi: GoiDaParse, kq: dict) -> list[str]:
    """Lỗi phải sửa trước khi lập hồ sơ."""
    loi = []
    if kh.get("ma_tbmt") != kq["ma_tbmt"]:
        loi.append(f"kế hoạch của {kh.get('ma_tbmt')}, gói đang mở là {kq['ma_tbmt']}")
    co = {y["id"] for y in kq["yeu_cau"]}
    phan = {p["code"] for p in goi.phan_lo}
    ma = [t["ma"] for t in kh["tai_lieu"]]
    loi += [f"trùng mã tài liệu {m}" for m in sorted({m for m in ma if ma.count(m) > 1})]
    loi += [f"không có phần {p} trong HSMT" for p in kh.get("phan", {}) if phan and p not in phan]
    for t in [*kh["tai_lieu"], *kh.get("khong_ap_dung", [])]:
        ten = t.get("ma") or "khong_ap_dung"
        loi += [f"{ten}: không có yêu cầu {y}" for y in t["yeu_cau"] if y not in co]
    for t in kh["tai_lieu"]:
        if t["loai"] not in LAM_RO and not t.get("lam_ro"):
            loi.append(f"{t['ma']}: loại {t['loai']} không có trong bảng làm rõ, cần `lam_ro` kèm block_id")
        if t.get("lam_ro") and t["lam_ro"].get("block_id") not in goi.khoi:
            loi.append(f"{t['ma']}: `lam_ro` thiếu block_id có trong HSMT")
        trich = [x for f in t.get("file", []) for x in f.get("trich", [])]
        if trich and t["loai"] == "nhan_su":
            loi.append(f"{t['ma']}: hồ sơ nhân sự là dữ liệu cá nhân, không đưa `trich` vào kế hoạch")
        if trich and not kh.get("boc_tach"):
            loi.append(f"{t['ma']}: có `trich` mà kế hoạch chưa ghi thư mục `boc_tach`")
        loi += [f"{t['ma']}: số {', '.join(la)} của '{x['truong']}' không có trong câu trích" for x in trich
                if (la := du._so_la(x["gia_tri"], x["quote"]) or boc_tach.ngay_la(x["gia_tri"], x["quote"]))]
        if t.get("phan") and t["phan"] not in kh.get("phan", {}):
            loi.append(f"{t['ma']}: phần {t['phan']} không có trong `phan`")
    loi += [f"khong_ap_dung {', '.join(x['yeu_cau'])}: chưa ghi lý do" for x in kh.get("khong_ap_dung", [])
            if not x.get("ly_do")]
    for o in kh.get("webform", []):
        if not o.get("block_id"):
            if o.get("gia_tri"):
                loi.append(f"webform {o['mau']} '{o['o']}': có giá trị mà không dẫn block_id")
        elif o["block_id"] not in goi.khoi:
            loi.append(f"webform {o['mau']} '{o['o']}': không có khối {o['block_id']}")
        elif la := du._so_la(o.get("gia_tri") or "", goi.khoi[o["block_id"]].van_ban):
            loi.append(f"webform {o['mau']} '{o['o']}': số {', '.join(la)} không có trong {o['block_id']}")
    return loi


def trang_thai(t: dict) -> str:
    if t.get("webform"):
        return WEBFORM
    if not t.get("file"):
        return THIEU
    if t.get("ban_nhap"):
        return NHAP
    return CAN_XEM if t.get("con_thieu") else CO


def _lam_ro(t: dict) -> tuple[str, str]:
    if x := t.get("lam_ro"):
        return x["noi_dung"], f"E-HSMT [{x['block_id']}]"
    return LAM_RO[t["loai"]]


def ma_tran(kh: dict, kq: dict, chao: dict[str, dict]) -> tuple[list[dict], list[str]]:
    """Mỗi yêu cầu một dòng (yêu cầu kỹ thuật: mỗi thông số một dòng). Trả thêm danh sách yêu cầu chưa được xếp."""
    theo_yc: dict[str, list[dict]] = {}
    for t in kh["tai_lieu"]:
        for y in t["yeu_cau"]:
            theo_yc.setdefault(y, []).append(t)
    bo = {y: x["ly_do"] for x in kh.get("khong_ap_dung", []) for y in x["yeu_cau"]}
    ky_thuat: dict[str, list[tuple[str, dict]]] = {}
    for p, c in chao.items():
        for d in c["dap_ung"]:
            ky_thuat.setdefault(_goc(d["id"]), []).append((p, d))
    out, chua = [], []
    for y in kq["yeu_cau"]:
        nen = {"id": y["id"], "phan": y.get("phan_lo") or "Cả gói", "noi_dung": y["noi_dung"], "quote": y["quote"],
               "nguon": f"{y.get('nguon', '')} [{y['block_id']}]", "tang": (tang_cua(y) or "")[:1],
               "tai_lieu": "", "bang_chung": "", "gia_dinh": "", "lam_ro": "", "can_cu": "", "mau": None}
        tl = theo_yc.get(y["id"], [])
        for p, d in ky_thuat.get(y["id"], []):
            lr = LAM_RO["ky_thuat"]
            out.append({**nen, "id": d["id"], "phan": p, "noi_dung": d["noi_dung"], "quote": d["nguyen_van"],
                        "tai_lieu": ", ".join(["Bảng đáp ứng", *(t["ma"] for t in tl)]),
                        "trang_thai": f"{du.KET_QUA[d['ket_qua']]}; {du.BANG_CHUNG[d['trang_thai']]}",
                        "bang_chung": "\n".join(d["bang_chung"]), "gia_dinh": d.get("gia_dinh") or "",
                        "lam_ro": "" if d["viec"] == "xong" else lr[0], "can_cu": "" if d["viec"] == "xong" else lr[1],
                        "mau": _MAU_TT[CO] if d["viec"] == "xong" else du._MAU.get(d["viec"])})
        if y["id"] in ky_thuat:
            continue
        if tl:
            tt = {trang_thai(t) for t in tl}
            yeu = next(x for x in TRANG_THAI if x in tt)  # tài liệu kém nhất quyết định trạng thái của yêu cầu
            t0 = next(t for t in tl if trang_thai(t) == yeu)
            lr = _lam_ro(t0) if yeu != CO else ("", "")
            out.append({**nen, "tai_lieu": ", ".join(t["ma"] for t in tl), "trang_thai": TRANG_THAI[yeu],
                        "bang_chung": "\n".join(Path(f["nguon"]).name for t in tl for f in t.get("file", []))
                        or ("" if yeu == WEBFORM else "chưa có bằng chứng"),
                        "gia_dinh": t0.get("gia_dinh", "") if yeu != CO else "",
                        "lam_ro": lr[0], "can_cu": lr[1], "mau": _MAU_TT.get(yeu)})
        elif y["id"] in bo:
            out.append({**nen, "trang_thai": "Không áp dụng", "bang_chung": bo[y["id"]]})
        elif y["nhom"] == "hop_dong" and nen["tang"] != "A":
            out.append({**nen, "trang_thai": "Thực hiện khi có hợp đồng, không nộp trong E-HSDT"})
        else:
            chua.append(y["id"])
            out.append({**nen, "trang_thai": "CHƯA XẾP vào tài liệu nào", "mau": _MAU_TT[""]})
    return out, chua


def can_bo_sung(kh: dict) -> list[dict]:
    """Tài liệu còn thiếu hoặc phải xem lại, xếp việc không sửa được sau đóng thầu lên trước."""
    hang = [t for t in kh["tai_lieu"] if trang_thai(t) in (THIEU, CAN_XEM, NHAP)]
    bac = {_KHONG: 0, _HAN_CHE: 1}
    return sorted(hang, key=lambda t: (bac.get(_lam_ro(t)[0], 2), list(TRANG_THAI).index(trang_thai(t))))


def thong_tin_giay_to(kh: dict) -> list[dict]:
    """Thông tin chép từ giấy tờ (số giấy, ngày, model...), mỗi dòng kèm kết quả kiểm câu trích với bản bóc tách."""
    return [{"ma": t["ma"], "file": Path(f["nguon"]).name, **x,
             "ket_qua": boc_tach.kiem_trich(f["nguon"], kh["boc_tach"], x["trang"], x["quote"])}
            for t in kh["tai_lieu"] for f in t.get("file", []) if Path(f["nguon"]).is_file() for x in f.get("trich", [])]


def cau_hinh_da_khoa(chao: dict[str, dict]) -> list[str]:
    """Phần nào chưa khóa cấu hình, hoặc bản khóa khác bản đang chào."""
    out = []
    for p, c in chao.items():
        k = c["khac_ban_khoa"]
        if not k.get("phien_ban"):
            out.append(f"{p}: cấu hình chào chưa khóa")
        elif any(k.get(x) for x in ("them", "bot", "doi_so_luong")):
            out.append(f"{p}: cấu hình đang chào khác bản khóa v{k['phien_ban']}, cần duyệt và khóa bản mới")
    return out


def tham_chieu_thieu(chao: dict[str, dict], ten_file: set[str]) -> list[str]:
    """Tài liệu bảng đáp ứng dẫn mà gói nộp không có file cùng tên (chủ đầu tư tra theo tên file)."""
    return [f"{p}: bảng đáp ứng dẫn '{f}' nhưng gói nộp không có file tên này" for p, c in chao.items()
            for f in sorted({Path(re.split(r" tr\.\d", b)[0]).name for d in [*c["dap_ung"], *c["cau_hinh"]]
                             for b in d["bang_chung"] if not b.endswith("(NCC)")} - ten_file)]


# ---------------------------------------------------------------- dữ liệu webform


def bang_10b(kh: dict, chao: dict[str, dict]) -> list[list]:
    """Cột nhà thầu tự điền của Mẫu 10B. Thiếu thì ghi [cần điền]: 'theo đề xuất kỹ thuật' là bị loại."""
    out = []
    for p, c in chao.items():
        them = kh["phan"][p].get("mau_10b", {})
        may = next(d for d in c["cau_hinh"] if d["may_chinh"])
        con = "; ".join(" ".join(x for x in (d["ten"], d["model"]) if x) + f" ({d['so_luong']:g} {d['don_vi']})"
                        for d in c["cau_hinh"] if not d["may_chinh"])
        gt = {"mat_hang": may["ten"], "ky_ma_hieu": may["model"], "nhan_hieu": "", "nam_san_xuat": "",
              "xuat_xu": may["xuat_xu"], "hang": may["hang"], **them}
        out.append([p, *(gt[k] or CAN_DIEN for k in ("mat_hang", "ky_ma_hieu", "nhan_hieu", "nam_san_xuat", "xuat_xu",
                                                     "hang")), con, gt.get("can_xem", "")])
    return out


def _webform(wb, kh: dict, goi: GoiDaParse, chao: dict, kho: dict | None) -> None:
    ten = {p["code"]: p["name"] for p in goi.phan_lo}
    trong = lambda n: [CAN_DIEN] * n
    du._ve_bang(wb.create_sheet("WF_Thong_tin"), (
        ("Mẫu", 10), ("Ô / nội dung", 44), ("Giá trị", 44), ("Ghi chú", 60), ("Nguồn trong E-HSMT", 24)),
        [([o["mau"], o["o"], o.get("gia_tri") or CAN_DIEN, o.get("ghi_chu", ""), o.get("block_id", "")],
          None if o.get("gia_tri") else _MAU_TT[THIEU]) for o in kh.get("webform", [])])
    du._ve_bang(wb.create_sheet("WF_10B"), (
        ("Mã phần", 16), ("Mặt hàng dự thầu", 34), ("Ký mã hiệu", 34), ("Nhãn hiệu", 18), ("Năm sản xuất", 14),
        ("Xuất xứ", 14), ("Hãng sản xuất", 18), ("Cấu hình kèm theo", 70), ("Cần xem trước khi nhập", 60)),
        [(h, _MAU_TT[THIEU] if CAN_DIEN in h or h[-1] else None) for h in bang_10b(kh, chao)])
    du._ve_bang(wb.create_sheet("WF_12.1_gia"), (
        ("Mã phần", 16), ("Tên phần", 44), ("Đơn giá dự thầu gồm thuế, phí (VND)", 30), ("Ghi chú", 60)),
        [([p, ten.get(p, ""), CAN_DIEN, "Người dùng quyết định giá; thành tiền và tổng do Hệ thống tính"],
          _MAU_TT[THIEU]) for p in chao])
    kho = kho or {"hop_dong": [], "hd_khong_ht": [], "hd_khong_ht_khai": None, "tai_chinh": []}
    cot = ("ten", "ngay_ky", "ngay_hoan_thanh", "gia_tri_vnd", "ty_le_lien_danh", "vai_tro", "chu_dau_tu", "chung_loai",
           "ma_hs")
    du._ve_bang(wb.create_sheet("WF_05A_hop_dong"), tuple((c, 22) for c in (
        "Tên và số hợp đồng", "Ngày ký", "Ngày hoàn thành", "Giá hợp đồng (VND)", "Tỷ lệ đảm nhận (liên danh)", "Vai trò",
        "Chủ đầu tư", "Chủng loại hàng hóa", "Mã HS")),
        [([h.get(c) if h.get(c) is not None else "" for c in cot], None) for h in kho["hop_dong"]]
        or [(trong(9), _MAU_TT[THIEU])])
    du._ve_bang(wb.create_sheet("WF_07_08"), (
        ("Mẫu", 10), ("Năm", 12), ("Tổng tài sản", 22), ("Tổng nợ", 22), ("Doanh thu (không VAT)", 24), ("Nội dung", 60)),
        [(["08", t["nam"], t["tong_tai_san"], t["tong_no"], t["doanh_thu"], ""], None) for t in kho["tai_chinh"]]
        + [(["07", h["nam"], "", "", "", h["mo_ta"]], None) for h in kho["hd_khong_ht"]]
        + ([] if kho["tai_chinh"] else [(["08", *trong(4), "Số liệu theo báo cáo tài chính"], _MAU_TT[THIEU])])
        + [(["07", "", "", "", "", kho["hd_khong_ht_khai"] or CAN_DIEN],
            None if kho["hd_khong_ht_khai"] else _MAU_TT[THIEU])])


# ---------------------------------------------------------------- lập cả bộ


def _xuat_bang(kh, goi, kq, chao, kho, mt, bs, giay, goi_r, chan, dich: Path) -> None:
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "Can_bo_sung"
    hang = []
    for i, t in enumerate(bs, 1):
        lr = _lam_ro(t)
        hang.append(([i, t["ma"], t["ten"], t.get("phan") or "Cả gói", TRANG_THAI[trang_thai(t)],
                      t.get("con_thieu") or "Chưa có file nào", t.get("nguoi_cap", ""), t.get("han", "Trước đóng thầu"),
                      lr[0], lr[1], t.get("gia_dinh", ""), ", ".join(t["yeu_cau"]), t["thu_muc"], "", ""],
                     _MAU_TT[trang_thai(t)]))
    du._ve_bang(ws, (("TT", 5), ("Mã", 8), ("Tài liệu", 44), ("Phần", 16), ("Trạng thái", 20), ("Còn thiếu gì", 56),
                     ("Ai cung cấp", 24), ("Hạn", 20), ("Khắc phục được qua làm rõ?", 30), ("Căn cứ", 24),
                     ("Giả định đang dùng", 34), ("Yêu cầu HSMT", 24), ("Thư mục nộp", 34), ("Ngày nhận", 12),
                     ("Ghi chú của người dùng", 30)), hang)
    du._ve_bang(wb.create_sheet("Thong_so_can_xu_ly"), (
        ("Phần", 16), ("Mã YC", 12), ("Yêu cầu nguyên văn", 50), ("Giá trị chào", 36), ("Việc còn lại", 32),
        ("Lý do", 60), ("Trạng thái bằng chứng", 26)),
        [([p, d["id"], d["nguyen_van"], d["gia_tri_chao"], du.VIEC[d["viec"]], d["ly_do"], du.BANG_CHUNG[d["trang_thai"]]],
          du._MAU.get(d["viec"])) for v in du.VIEC if v not in ("xong", "cam_ket")
         for p, c in chao.items() for d in c["dap_ung"] if d["viec"] == v])
    du._ve_bang(wb.create_sheet("Ma_tran"), (
        ("Mã YC", 12), ("Phần", 16), ("Tầng", 6), ("Yêu cầu", 46), ("Nguyên văn", 50), ("Đáp ứng bằng", 22),
        ("Trạng thái", 34), ("Bằng chứng / file", 50), ("Giả định đang dùng", 34), ("Khắc phục được qua làm rõ?", 30),
        ("Căn cứ", 24), ("Nguồn trong E-HSMT", 34)),
        [([m["id"], m["phan"], m["tang"], m["noi_dung"], m["quote"], m["tai_lieu"], m["trang_thai"], m["bang_chung"],
           m["gia_dinh"], m["lam_ro"], m["can_cu"], m["nguon"]], m["mau"]) for m in mt])
    mau = {boc_tach.KHOP: _MAU_TT[CO], boc_tach.DOC_ANH: _MAU_TT[CAN_XEM]}
    du._ve_bang(wb.create_sheet("Thong_tin_giay_to"), (
        ("Mã", 8), ("File", 44), ("Trang", 8), ("Thông tin", 26), ("Giá trị", 40), ("Câu trong giấy tờ", 60),
        ("Kiểm câu trích", 32), ("Người kiểm xác nhận", 24)),
        [([g["ma"], g["file"], g["trang"], g["truong"], g["gia_tri"], g["quote"], boc_tach.KET_QUA[g["ket_qua"]], ""],
          mau.get(g["ket_qua"], _MAU_TT[THIEU])) for g in giay])
    _webform(wb, kh, goi, chao, kho)
    theo_ma: dict[str, list[dict]] = {}
    for f in goi_r["file"]:
        theo_ma.setdefault(f["ma"], []).append(f)
    hang = []
    for t in kh["tai_lieu"]:
        if trang_thai(t) == WEBFORM:
            continue
        for f in theo_ma.get(t["ma"]) or [None]:
            ky = "" if not f or f["da_ky_so"] is None else "Có chữ ký số" if f["da_ky_so"] else "Chưa ký số"
            hang.append(([t["ma"], t["ten"], f["duong_dan"] if f else t["thu_muc"] + "/", TRANG_THAI[trang_thai(t)],
                          f["so_trang"] if f else "", f"{f['kich_thuoc'] / 1024:.0f}" if f else "", ky,
                          "; ".join(f["loi"]) or "Đạt" if f else "", f["sha256"] if f else "", ""],
                         _MAU_TT[trang_thai(t)]))
    du._ve_bang(wb.create_sheet("Danh_muc_nop"), (
        ("Mã", 8), ("Tài liệu", 44), ("Đường dẫn trong gói nộp", 70), ("Trạng thái", 22), ("Số trang/sheet", 10),
        ("KB", 10), ("Chữ ký số", 14), ("Kiểm file", 30), ("SHA-256", 30), ("Người dùng đã tải lên", 16)), hang)
    du._ve_bang(wb.create_sheet("Chua_duoc_nop"), (("Điều phải xong trước khi nộp", 120),), [([x], None) for x in chan])
    wb.save(dich)


def lap(goi_dir: str | Path, ke_hoach: str | Path, ra: str | Path | None = None, conn=None) -> dict:
    """Kế hoạch hồ sơ → bảng tổng hợp, các mẫu của HSMT, thuyết minh nháp và thư mục gói nộp. Đường dẫn trong kế hoạch
    tính từ thư mục chứa file kế hoạch, `ra` mặc định cũng là thư mục đó. Trả tóm tắt; có `loi` thì không ghi gì."""
    from bid_core import hsdt_word, luu_hanh

    goi, ke_hoach = load_goi(goi_dir), Path(ke_hoach)
    ra = Path(ra) if ra else ke_hoach.parent
    kq = du._ket_qua(goi_dir)
    kh = json.loads(ke_hoach.read_text(encoding="utf-8"))
    if loi := kiem_ke_hoach(kh, goi, kq):
        return {"loi": loi}
    chao = {p: json.loads((ke_hoach.parent / x["chao"]).read_text(encoding="utf-8")) for p, x in kh["phan"].items()}
    if sai := [f"file cấu hình của {p} là của {c['ma_tbmt']} {c['ma_phan']}" for p, c in chao.items()
               if (c["ma_tbmt"], c["ma_phan"]) != (kq["ma_tbmt"], p)]:
        return {"loi": sai}
    lh = luu_hanh.kiem(ke_hoach.parent / kh["luu_hanh"]) if kh.get("luu_hanh") else {"loi": [], "mon": []}
    if lh["loi"]:
        return {"loi": lh["loi"]}
    ra.mkdir(parents=True, exist_ok=True)
    if kh.get("boc_tach"):
        kh["boc_tach"] = ke_hoach.parent / kh["boc_tach"]
    muc = []
    for t in kh["tai_lieu"]:
        t["file"] = [{"nguon": str(ke_hoach.parent / f["nguon"]), **{k: v for k, v in f.items() if k != "nguon"}}
                     for f in t.get("file", [])]
        if t.get("mau"):  # mẫu của HSMT (chép nguyên văn) hoặc thuyết minh do code ghép
            t["file"] += [{"nguon": str(p)} for p in hsdt_word.tao_mau(t, kh, goi, chao, Path(goi_dir), ra / "mau")]
            t["ban_nhap"] = True
        muc += [{"ma": t["ma"], "thu_muc": t["thu_muc"], "ban_nhap": t.get("ban_nhap"), **f} for f in t["file"]]
    goi_r = goi_nop.lap(muc, ra / "goi-nop", kh.get("toi_da_mb"))
    mt, chua = ma_tran(kh, kq, chao)
    bs = can_bo_sung(kh)
    giay = thong_tin_giay_to(kh)
    dem = {TRANG_THAI[k]: n for k in TRANG_THAI if (n := sum(trang_thai(t) == k for t in kh["tai_lieu"]))}
    chan = [*goi_r["loi"], *cau_hinh_da_khoa(chao), *tham_chieu_thieu(chao, {Path(f["duong_dan"]).name for f in goi_r["file"]}), *(f"{y}: chưa xếp vào tài liệu nào" for y in chua),
            *(f"{g['ma']}: '{g['truong']}' ({g['file']} tr.{g['trang']}): {boc_tach.KET_QUA[g['ket_qua']]}" for g in giay
              if g["ket_qua"] != boc_tach.KHOP),
            *(f"{t['ma']} {t['ten']}: {TRANG_THAI[trang_thai(t)].lower()}" for t in bs
              if t.get("han", "Trước đóng thầu") == "Trước đóng thầu"),
            *(f"{p}: {n} thông số kỹ thuật còn việc phải xử lý" for p, c in chao.items()
              if (n := sum(d["viec"] not in ("xong", "cam_ket") for d in c["dap_ung"]))),
            *(f"Số lưu hành, {m['ma']} {m['ten']}: {c['noi_dung']}" for m in lh["mon"] for c in m["co"] if c["muc"] == "chan"),
            *(f"{k}: {'; '.join(x)}" for k, x in goi_nop.kiem(ra / "goi-nop")["word_can_sua"].items())]
    if not kh.get("toi_da_mb"):
        chan.append("Chưa kiểm giới hạn dung lượng file của muasamcong: xem trên trang nộp thầu")
    f = ra / f"{kq['ma_tbmt']}-HSDT-tong-hop.xlsx"
    _xuat_bang(kh, goi, kq, chao, nang_luc.hien_hanh(conn) if conn else None, mt, bs, giay, goi_r, chan, f)
    return {"tong_hop": str(f), "goi_nop": str(ra / "goi-nop"), "so_yeu_cau": len(mt), "chua_xep": chua,
            "tai_lieu": dem, "so_file": len(goi_r["file"]), "chua_duoc_nop": chan, "loi": []}
