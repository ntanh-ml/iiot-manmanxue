"""i08 Mất mạng và gửi bù. Thiết kế (viết trước khi chạy), chạy THỜI GIAN THẬT ~14 phút:
- Nguồn: Sim_Furnace_01 và LineA_Pump01, mỗi thiết bị 1 mẫu / s (2 bản ghi / s). Mọi mẫu ghi vào SQLite cục bộ trước (pending), rồi mới gửi.
- Bên nhận: TCP 127.0.0.1, ghi SQLite riêng với khóa (device_id, seq), COMMIT xong mới trả ACK; trùng khóa thì bỏ qua và đếm.
- Uplink: 0–120 s thông | 120–720 s NGẮT (đóng cổng nghe, 10 phút) | sau 720 s thông lại. Nguồn dừng ở 840 s, rồi đợi xả hết.
- Gửi: lô tối đa 20 bản ghi theo thứ tự, nghỉ 0,5 s giữa hai lô (giới hạn ~40 bản ghi / s). Chỉ đánh dấu đã gửi sau ACK.
- Lô thứ 3 sau khi nối lại: bên nhận COMMIT rồi ĐÓNG kết nối, không trả ACK (mất xác nhận một lần).
- Đo: số sinh, tồn lớn nhất, gửi bù, trùng bị loại, thiếu, thời gian xả (từ lúc nối lại tới khi tồn ≤ 2 bản ghi lần đầu), tuổi lớn nhất của mẫu khi tới.
- `--nhanh`: chia mọi mốc cho 30, chỉ để thử mã, KHÔNG ghi data.
"""
import json, math, os, socket, sqlite3, sys, tempfile, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from chung import Log, phan_vi

NHANH = "--nhanh" in sys.argv
K = 30 if NHANH else 1
NGAT, NOI, DUNG = 120 / K, 720 / K, 840 / K
CONG, LO_GUI, NGHI = 5080, 20, 0.5 / (4 if NHANH else 1)
log = print if NHANH else Log("i08")
thu = tempfile.mkdtemp(prefix="i08_")
t0 = time.monotonic()
now = lambda: time.monotonic() - t0
thong = lambda: not (NGAT <= now() < NOI)
trung, het, mat_ack = [0], threading.Event(), dict(lo_sau_noi=0, da_lam=False, so_ban_ghi=0)


def nhan():
    db = sqlite3.connect(os.path.join(thu, "dich.db"))
    db.execute("create table if not exists d(device_id text, seq int, event_t real, recv_t real, value real, primary key(device_id, seq))")
    db.commit()
    srv = None
    while not het.is_set():
        if not thong():
            if srv: srv.close(); srv = None
            time.sleep(0.05); continue
        if srv is None:
            srv = socket.create_server(("127.0.0.1", CONG)); srv.settimeout(0.2)
        try:
            c, _ = srv.accept()
        except (TimeoutError, OSError):
            continue
        with c:
            c.settimeout(2)
            d = b""
            try:
                while not d.endswith(b"\n"):
                    p = c.recv(65536)
                    if not p: break
                    d += p
            except TimeoutError:
                continue
            if not d.endswith(b"\n"): continue
            lo = json.loads(d)
            for r in lo:
                cur = db.execute("insert or ignore into d values(?,?,?,?,?)", (r["device_id"], r["seq"], r["event_t"], now(), r["value"]))
                trung[0] += 1 - cur.rowcount
            db.commit()
            if now() >= NOI and not mat_ack["da_lam"]:
                mat_ack["lo_sau_noi"] += 1
                if mat_ack["lo_sau_noi"] == 3:
                    mat_ack.update(da_lam=True, so_ban_ghi=len(lo)); continue  # đã lưu, KHÔNG trả ACK
            c.sendall(b"ACK\n")
    db.close()


hd = sqlite3.connect(os.path.join(thu, "hang_doi.db"), check_same_thread=False)
hd.execute("pragma journal_mode=wal")
hd.execute("create table if not exists q(id integer primary key, device_id text, seq int, event_t real, value real, da_gui int default 0)")
hd.commit()
# Đánh số tiếp từ hàng đợi còn trên đĩa. Đếm lại từ 1 sau khi khởi động lại thì mẫu MỚI trùng khóa cũ, bên nhận sẽ bỏ như bản trùng.
# Dùng thật còn phải: (1) xóa bản ghi đã gửi thì lưu riêng số lớn nhất; (2) event_t là giờ UTC. Ở đây event_t = số giây từ lúc chạy, khởi động lại là về 0.
seq0 = hd.execute("select coalesce(max(seq), 0) from q").fetchone()[0]
kh = threading.Lock()
sinh = [0]


def nguon():
    i = 0
    while now() < DUNG:
        with kh:
            for dv, v in (("Sim_Furnace_01", 850 + 5 * math.sin(i / 60)), ("LineA_Pump01", 1450 + 8 * math.sin(i / 37))):
                hd.execute("insert into q(device_id,seq,event_t,value) values(?,?,?,?)", (dv, seq0 + i + 1, now(), round(v, 2)))
            hd.commit()
        sinh[0] += 2
        i += 1
        time.sleep(max(0, i / K - now()))


loi_gui, lo_ok = [0], [0]


def gui():
    while not het.is_set():
        with kh:
            rs = hd.execute("select id,device_id,seq,event_t,value from q where da_gui=0 order by id limit ?", (LO_GUI,)).fetchall()
        if rs:
            try:
                with socket.create_connection(("127.0.0.1", CONG), timeout=1) as s:
                    s.settimeout(2)
                    s.sendall(json.dumps([dict(device_id=r[1], seq=r[2], event_t=r[3], value=r[4]) for r in rs]).encode() + b"\n")
                    if s.recv(16) != b"ACK\n": raise OSError("không có ACK")
                with kh:
                    hd.executemany("update q set da_gui=1 where id=?", [(r[0],) for r in rs]); hd.commit()
                lo_ok[0] += 1
            except OSError:
                loi_gui[0] += 1
        time.sleep(NGHI)


for f in (nhan, nguon, gui):
    threading.Thread(target=f, daemon=True).start()
ton_max, ton_noi, xa_xong, chuoi, ke = 0, None, None, [], 0.0
while True:
    with kh:
        ton = hd.execute("select count(*) from q where da_gui=0").fetchone()[0]
    t = now()
    ton_max = max(ton_max, ton)
    if t >= NOI and ton_noi is None: ton_noi = ton; log(f"t={t:.1f}s nối lại, tồn {ton}")
    if t > NOI + 1 / K and xa_xong is None and ton <= 2: xa_xong = t; log(f"t={t:.1f}s xả xong, mất {t - NOI:.1f}s")
    if t >= ke:
        chuoi.append([round(t, 1), ton]); ke += 2 / K
        if len(chuoi) % 15 == 1: log(f"t={t:.0f}s tồn={ton} sinh={sinh[0]} lỗi gửi={loi_gui[0]}")
    if t > DUNG + 2 / K and ton == 0: break
    if t > DUNG + 300 / K: log("!! quá hạn"); break
    time.sleep(0.1)
het.set(); time.sleep(1)
d = sqlite3.connect(os.path.join(thu, "dich.db"))
n_dich = d.execute("select count(*) from d").fetchone()[0]
nguon_k = set(hd.execute("select device_id,seq from q").fetchall())
dich_k = set(d.execute("select device_id,seq from d").fetchall())
# Khóa đủ chưa chắc nội dung đúng: so cả giờ đo + giá trị, và thứ tự ghi ở đích (rowid) của từng thiết bị
nd_nguon = {(a, b): (c, e) for a, b, c, e in hd.execute("select device_id,seq,event_t,value from q")}
theo_tb, sai_nd = {}, 0
for a, b, c, e in d.execute("select device_id,seq,event_t,value from d order by rowid"):
    sai_nd += nd_nguon.get((a, b)) != (c, e); theo_tb.setdefault(a, []).append(b)
nguoc = sum(q < p for s in theo_tb.values() for p, q in zip(s, s[1:]))
tuoi = [a for (a,) in d.execute("select recv_t-event_t from d")]
tuoi_thuong = [a for (a,) in d.execute("select recv_t-event_t from d where event_t<?", (NGAT - 2,))]
bu = d.execute("select count(*) from d where event_t>=? and event_t<?", (NGAT, NOI)).fetchone()[0]
kq = dict(tham_so=dict(ngat_s=NGAT, noi_lai_s=NOI, nguon_dung_s=DUNG, thiet_bi=2, mau_moi_giay=2, lo=LO_GUI, nghi_giua_lo_s=NGHI),
          so_sinh=len(nguon_k), so_dich=n_dich, thieu=len(nguon_k - dich_k), thua=len(dich_k - nguon_k), sai_noi_dung=sai_nd, nguoc_thu_tu=nguoc, ton_lon_nhat=ton_max, ton_luc_noi_lai=ton_noi,
          ban_ghi_do_trong_luc_ngat=bu, trung_bi_loai=trung[0], mat_ack=mat_ack, lan_gui_loi=loi_gui[0], lo_gui_thanh_cong=lo_ok[0],
          thoi_gian_xa_s=None if xa_xong is None else round(xa_xong - NOI, 1), tuoi_lon_nhat_s=round(max(tuoi), 1),
          tuoi_binh_thuong_p50_s=round(phan_vi(tuoi_thuong, .5), 3), tuoi_binh_thuong_p95_s=round(phan_vi(tuoi_thuong, .95), 3), ton_theo_thoi_gian=chuoi)
log(json.dumps({k: v for k, v in kq.items() if k != "ton_theo_thoi_gian"}, ensure_ascii=False))
if not NHANH:
    log.luu(kq)
