"""i09 Deadband. Thiết kế (viết trước khi chạy):
- Sim_Furnace_01, thang đo 0–1200 °C, lấy mẫu 1 s, 3600 mẫu, nhiễu Gauss σ = 1,5 °C, seed 2026. Một lần chạy, không chỉnh tín hiệu sau khi thấy số.
  0–1200 s: ổn định 850 °C | 1200–2400 s: dốc chậm +20 °C | 2400–3000 s: ổn định 870 °C, xung +40 °C dài 5 s ở 2600 s, xung +5 °C dài 5 s ở 2800 s (NHỎ hơn vùng chết)
  3000–3600 s: bước −30 °C ở 3000 s.
- Nhánh A: gửi mọi mẫu. Nhánh B: deadband 0,5% toàn thang = 6 °C, so với LẦN GỬI GẦN NHẤT, gửi khi |x − x_gửi| > 6.
- Nhánh C: trung bình trượt 10 mẫu, gửi mọi mẫu (tách riêng tác động làm mượt). Nhánh B2: B + tin nhịp tim mỗi 60 s khi im lặng.
- Cùng payload JSON; byte = độ dài payload UTF-8 (không gồm TCP/MQTT header).
- Sai lệch: bên nhận giữ giá trị cuối, so với mẫu gốc (có nhiễu) từng giây; báo theo từng đoạn.
- "Thấy thay đổi lớn": giây đầu tiên kể từ bước −30 °C mà giá trị bên nhận đã đổi ≥ 15 °C (nửa bước) so với 870 °C.
"""
import json, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from chung import Log

log = Log("i09")
N, LO, HI, SIG = 3600, 0.0, 1200.0, 1.5
DB = 0.005 * (HI - LO)
rng = random.Random(2026)


def that(t):
    if t < 1200: return 850.0
    if t < 2400: return 850.0 + 20.0 * (t - 1200) / 1200
    x = 870.0 if t < 3000 else 840.0
    if 2600 <= t < 2605: x += 40
    if 2800 <= t < 2805: x += 5
    return x


TH = [that(t) for t in range(N)]
X = [round(v + rng.gauss(0, SIG), 2) for v in TH]
C = [sum(X[max(0, t - 9):t + 1]) / len(X[max(0, t - 9):t + 1]) for t in range(N)]


def goi(t, v, seq):
    xau = v != v   # NaN = cảm biến không có số đo: gửi null + quality bad
    return len(json.dumps({"device_id": "Sim_Furnace_01", "event_time": f"2027-07-24T{t // 3600:02d}:{t // 60 % 60:02d}:{t % 60:02d}Z", "value": None if xau else round(v, 2), "unit": "degC", "quality": "bad" if xau else "good", "seq": seq}, separators=(",", ":")).encode())


def phat(nguon, db=None, nhip=None):
    gui, nhan, cuoi, tcuoi, byte = [], [], None, 0, 0
    for t, v in enumerate(nguon):
        if cuoi is None or db is None or abs(v - cuoi) > db or (v != v) != (cuoi != cuoi) or (nhip and t - tcuoi >= nhip):
            gui.append(t); byte += goi(t, v, len(gui)); cuoi, tcuoi = v, t
        nhan.append(cuoi)
    return gui, nhan, byte


DOAN = {"on_dinh_0_1200": (0, 1200), "doc_cham_1200_2400": (1200, 2400), "xung_2400_3000": (2400, 3000), "buoc_3000_3600": (3000, 3600)}
kq = {}
for ten, (ng, db, nh) in {"A_moi_mau": (X, None, None), "B_deadband": (X, DB, None), "B2_deadband_nhip60": (X, DB, 60), "C_trung_binh_truot_10": (C, None, None)}.items():
    gui, nhan, byte = phat(ng, db, nh)
    sai = [abs(a - b) for a, b in zip(nhan, X)]
    thay = next((t for t in range(3000, N) if nhan[t] <= 870 - 15), None)
    im = max([b - a for a, b in zip(gui, gui[1:])] + [N - gui[-1]])
    kq[ten] = dict(so_tin=len(gui), byte=byte, ti_le_tin=round(len(gui) / N, 4), sai_lech_tb=round(sum(sai) / N, 3), sai_lech_lon_nhat=round(max(sai), 2),
                   thay_buoc_sau_s=None if thay is None else thay - 3000, dinh_xung_40=round(max(nhan[2600:2605]), 2), dinh_xung_5=round(max(nhan[2800:2805]), 2),
                   co_gui_trong_xung_5=any(2800 <= t < 2805 for t in gui), im_lang_lau_nhat_s=im,
                   theo_doan={d: dict(so_tin=sum(a <= t < b for t in gui), sai_lech_tb=round(sum(sai[a:b]) / (b - a), 3), sai_lech_lon_nhat=round(max(sai[a:b]), 2)) for d, (a, b) in DOAN.items()})
    log(ten, json.dumps({k: v for k, v in kq[ten].items()}, ensure_ascii=False))
gA, gB = phat(X), phat(X, DB)
log(f"deadband {DB} °C: {kq['B_deadband']['so_tin']} / {N} tin")
log.luu({"tham_so": dict(so_mau=N, chu_ky_s=1, thang_do=[LO, HI], deadband_phan_tram=0.5, deadband_do=DB, nhieu_sigma=SIG, seed=2026), "ket_qua": kq,
         "chuoi": {"t": list(range(N)), "mau": X, "that": [round(v, 3) for v in TH], "gui_B": gB[0], "nhan_B": gB[1], "truot_C": [round(v, 2) for v in C]}})
