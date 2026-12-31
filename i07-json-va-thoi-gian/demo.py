"""i07 JSON + thời gian + đơn vị. Thiết kế (viết trước khi chạy):
- 2 nguồn giả cho CÙNG một thời điểm: Sim_Furnace_01 ghi 08:00+08:00 và °C, LineA_Pump01 ghi 00:00Z và °F.
- Chuẩn hóa: event_time -> UTC, °F -> °C, GIỮ giá trị gốc; received_at để riêng.
- Bản ghi lỗi có chủ ý: sai kiểu value, thiếu event_time, thiếu offset múi giờ, value null, value 0 thật, đồng hồ nhanh 7 s, đến trễ 600 s.
- Bộ kiểm tách: loi_cau_truc (loại) / co (gắn cờ, vẫn giữ). Ngưỡng lệch đồng hồ 2 s (tự đặt cho bài tập).
Quy ước: event_time > received_at + 2 s => chỉ kết luận "đồng hồ nguồn nhanh" (không thể đo trước khi nhận). Đến trễ KHÔNG tự suy ra lệch đồng hồ.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from datetime import datetime, timezone
from chung import Log

log = Log("i07")
R = "2027-07-10T00:00:00.400Z"  # giờ nhận giả định (cố định để chạy lại ra cùng số)
BAN_GHI = [
    ("A_gio_dia_phuong", dict(device_id="Sim_Furnace_01", seq=1, event_time="2027-07-10T08:00:00+08:00", received_at=R, value=265.0, unit="degC", quality="good")),
    ("B_utc_do_F", dict(device_id="LineA_Pump01", seq=1, event_time="2027-07-10T00:00:00Z", received_at=R, value=149.0, unit="degF", quality="good")),
    ("C_sai_kieu", dict(device_id="Sim_Furnace_01", seq=2, event_time="2027-07-10T00:00:00Z", received_at=R, value="265", unit="degC", quality="good")),
    ("D_thieu_event_time", dict(device_id="Sim_Furnace_01", seq=3, received_at=R, value=265.1, unit="degC", quality="good")),
    ("E_thieu_mui_gio", dict(device_id="Sim_Furnace_01", seq=4, event_time="2027-07-10T08:00:00", received_at=R, value=265.2, unit="degC", quality="good")),
    ("F_thieu_gia_tri", dict(device_id="Sim_Furnace_01", seq=5, event_time="2027-07-10T00:00:00Z", received_at=R, value=None, unit="degC", quality="bad")),
    ("G_so_0_that", dict(device_id="LineA_Pump01", seq=2, event_time="2027-07-10T00:00:00Z", received_at=R, value=0.0, unit="rpm", quality="good")),
    ("H_dong_ho_nhanh_7s", dict(device_id="LineA_Pump01", seq=3, event_time="2027-07-10T00:00:07.400Z", received_at=R, value=1450.0, unit="rpm", quality="good")),
    ("I_den_tre_600s", dict(device_id="Sim_Furnace_01", seq=6, event_time="2027-07-09T23:50:00.400Z", received_at=R, value=263.9, unit="degC", quality="good")),
]
KIEU = {"device_id": str, "seq": int, "event_time": str, "received_at": str, "unit": str, "quality": str}


def gio(s):
    """Trả (giờ, lỗi)."""
    try:
        d = datetime.fromisoformat(s)
        return (d.astimezone(timezone.utc), None) if d.tzinfo else (None, "không có múi giờ, không biết là lúc nào")
    except (TypeError, ValueError, OverflowError): return None, "không đọc được"


def xu_ly(b):
    loi, co, ra = [], [], {}
    for k, t in KIEU.items():
        if k == "event_time" and k not in b:
            co.append("thiếu event_time: dùng received_at, phải ghi rõ"); continue
        if not isinstance(b.get(k), t) or isinstance(b.get(k), bool):
            loi.append(f"{k}: thiếu hoặc sai kiểu")
    v = b.get("value")
    if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))):
        loi.append(f"value: cần số, nhận {type(v).__name__}")
    elif v is not None and not abs(v) < 1e300:   # json.loads của Python nhận cả NaN / Infinity và số nguyên dài tùy ý
        loi.append("value: NaN, vô cực hoặc quá lớn, không phải số đo")
    gio_ = {}
    for k in ("received_at", "event_time"):
        if isinstance(b.get(k), str):
            gio_[k], e = gio(b[k])
            if e: loi.append(f"{k}: {e}")
    nhan, et = gio_.get("received_at"), gio_.get("event_time")
    if loi:
        return loi, co, ra
    if v is None:
        co.append("giá trị thiếu (null), KHÁC số 0")
    elif b["quality"] != "good":
        co.append(f"quality = {b['quality']}: giữ giá trị nhưng không dùng như số đo tốt")
    ra["quality"] = b["quality"]
    if et:
        tre = (nhan - et).total_seconds()
        ra["tre_s"] = round(tre, 3)
        if tre < -2:
            co.append(f"event_time sau giờ nhận {-tre:.1f} s: đồng hồ nguồn chạy nhanh")
        elif tre > 60:
            co.append(f"đến trễ {tre:.0f} s: có thể gửi bù, chưa kết luận lệch đồng hồ")
    ra["event_time_utc"] = (et or nhan).astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    ra["nguon_gio"] = "event_time" if et else "received_at"
    ra["value_goc"], ra["unit_goc"] = v, b["unit"]
    ra["value"], ra["unit"] = ((v - 32) * 5 / 9, "degC") if b["unit"] == "degF" and v is not None else (v, b["unit"])
    return loi, co, ra


kq = []
for ten, b in BAN_GHI:
    loi, co, ra = xu_ly(b)
    tt = "loại" if loi else ("gắn cờ" if co else "đạt")
    log(f"{ten:22s} {tt:7s} {loi or ''} {co or ''} {ra.get('event_time_utc', '')} {ra.get('value', '')} {ra.get('unit', '')}")
    kq.append(dict(ten=ten, ban_ghi=b, ket_luan=tt, loi_cau_truc=loi, co=co, chuan_hoa=ra))
a, b = kq[0]["chuan_hoa"]["event_time_utc"], kq[1]["chuan_hoa"]["event_time_utc"]
assert a == b == "2027-07-10T00:00:00.000Z"
assert kq[1]["chuan_hoa"]["value"] == 65.0
log("cùng thời điểm:", a == b, "| 149 °F ->", kq[1]["chuan_hoa"]["value"], "°C")
dem = {t: sum(k["ket_luan"] == t for k in kq) for t in ("đạt", "gắn cờ", "loại")}
log("tổng", dem)
log.luu({"cung_thoi_diem": a == b, "chenh_giay_A_B": 0, "dem": dem, "nguong_lech_dong_ho_s": 2, "ban_ghi": kq})
