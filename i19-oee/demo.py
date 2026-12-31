"""i19 OEE. Thiết kế (viết TRƯỚC khi chạy, 9/12/2026). Python thuần, dữ liệu giả, máy Sim_Press_01.
OEE = Availability × Performance × Quality (A = thời gian chạy / thời gian kế hoạch; P = nhịp chuẩn × tổng sản phẩm / thời gian chạy; Q = sản phẩm tốt / tổng).
Ca giả 8 giờ = 28800 s, đã trừ nghỉ 30 phút có kế hoạch -> thời gian kế hoạch 27000 s. Nhịp chuẩn 6,0 s/sản phẩm (tự đặt). Seed 20261209.
PLC giả, mỗi 1 s: bit RUN, bộ đếm tổng (16 bit, VỀ 0 một lần lúc đổi lô ở giây 15000), bộ đếm NG.
  Dừng dài: 3 lần (hỏng 20 phút, đổi khuôn 25 phút, chờ liệu 10 phút). Dừng ngắn: 60 lần, mỗi lần 8–25 s (ngẫu nhiên). Nhịp thật khi chạy: 6,0–7,0 s. NG: xác suất 3%.
Đo 4 thứ:
 1. A, P, Q, OEE từ dữ liệu 1 s (tính đúng: cộng dồn chênh lệch bộ đếm, xử lý về 0).
 2. Kiểm lại: OEE phải bằng (sản phẩm tốt × nhịp chuẩn) / thời gian kế hoạch.
 3. CÙNG ca đó, hệ thống chỉ coi là "dừng" khi dừng liên tục ≥ 60 s (bỏ dừng ngắn): A, P, Q, OEE đổi thế nào (chỉ khác một yếu tố này).
 4. Hai lỗi cố ý: (a) lấy bộ đếm cuối ca − đầu ca, không xử lý về 0; (b) nhịp chuẩn đặt nhầm 8,0 s thay vì 6,0 s.
Không chỉnh seed hay tham số sau khi thấy số.
"""
import os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from chung import Log

KH, NHIP, RESET = 27000, 6.0, 15000
log = Log("i19"); r = random.Random(20261209)
dung = [(4000, 1200, "故障"), (12000, 1500, "換模"), (20000, 600, "待料")]
dai = lambda t: any(a <= t < a + d for a, d, _ in dung)
ngan = []
while len(ngan) < 60:
    a, d = r.randrange(60, KH - 60), r.randint(8, 25)
    if any(dai(t) for t in range(a - 30, a + d + 30)) or any(abs(a - x) < 60 for x, _ in ngan): continue
    ngan.append((a, d))
stop = [dai(t) or any(a <= t < a + d for a, d in ngan) for t in range(KH)]
S = []  # (run, đếm tổng, đếm NG) như PLC đưa ra
tong = ng = thuc_tong = thuc_ng = 0; con = r.uniform(6, 7)
for t in range(KH):
    if t == RESET: tong = ng = 0
    if not stop[t]:
        con -= 1
        if con <= 0:
            tong += 1; thuc_tong += 1; con += r.uniform(6, 7)
            if r.random() < 0.03: ng += 1; thuc_ng += 1
    S.append((not stop[t], tong, ng))

def cong_don(i):
    s, truoc = 0, 0
    for x in S:
        s += x[i] - truoc if x[i] >= truoc else x[i]  # nhỏ hơn lần trước = bộ đếm đã về 0
        truoc = x[i]
    return s

def oee(chay, tong, ng, nhip=NHIP):
    A, P, Q = chay / KH, nhip * tong / chay, (tong - ng) / tong
    return dict(chay_s=chay, tong=tong, ng=ng, A=round(A, 4), P=round(P, 4), Q=round(Q, 4), OEE=round(A * P * Q, 4))

tong_d, ng_d = cong_don(1), cong_don(2)
assert (tong_d, ng_d) == (thuc_tong, thuc_ng)
chay = sum(x[0] for x in S)
dung60 = 0; k = 0
for x in S + [(True, 0, 0)]:
    if not x[0]: k += 1
    else: dung60 += k if k >= 60 else 0; k = 0
kq = {"ke_hoach_s": KH, "nhip_chuan_s": NHIP, "dung_dai": [dict(giay=d, ly_do=n) for _, d, n in dung], "so_dung_ngan": len(ngan), "tong_dung_ngan_s": sum(d for _, d in ngan)}
kq["1_dung"] = oee(chay, tong_d, ng_d)
kq["2_kiem_lai_OEE"] = round((tong_d - ng_d) * NHIP / KH, 4)
kq["3_bo_dung_duoi_60s"] = oee(KH - dung60, tong_d, ng_d)
kq["4a_khong_xu_ly_ve_0"] = oee(chay, S[-1][1] - S[0][1], S[-1][2] - S[0][2])
kq["4b_nhip_chuan_8s"] = oee(chay, tong_d, ng_d, 8.0)
kq["gia_tri_bo_dem"] = dict(truoc_khi_ve_0=S[RESET - 1][1], cuoi_ca=S[-1][1])
for a, b in kq.items(): log(a, b)
log.luu(kq)
