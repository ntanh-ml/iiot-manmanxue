"""i10 CSDL chuỗi thời gian. Thiết kế (viết TRƯỚC khi chạy, 9/12/2026). Dữ liệu giả: 10 thiết bị × 100 000 mẫu, 1 mẫu/giây = 1 000 000 điểm, nhiệt độ 1 chữ số thập phân (hình sin chậm + nhiễu, seed 10), mốc 2026-12-01 00:00 UTC.
Ba nơi lưu, CÙNG dữ liệu: (1) CSV (giờ ISO, thiết bị, giá trị); (2) SQLite bảng (thiết bị chữ, giờ số nguyên, giá trị) — đo cả KHÔNG và CÓ chỉ mục (thiết bị, giờ); (3) InfluxDB OSS 2.9.1 trong Docker, tag = thiết bị, field = temperature_c, ghi lô 10 000 dòng.
Đo: dung lượng sau khi ghi xong và ổn định (SQLite sau VACUUM; Influx = thư mục engine/data sau khi khởi động lại container và chờ 60 s, không tính WAL; ghi thêm WAL).
 [Bổ sung sau lần chạy 1, 9/12 11:57: lần 1 ra data 33 648 017 byte + WAL 6 607 834 byte, tức chưa ghi hết xuống đĩa và `du -sb` tính cả file chỉ mục cấp phát sẵn. Lần 2 đặt cold-duration 10 s, chờ WAL cạn (tối đa 5 phút), đo tách: file .tsm (dữ liệu), _series + index (chỉ mục), chỗ chiếm thật trên đĩa. Dữ liệu và truy vấn giữ nguyên.]
Truy vấn: Q1 = 1 thiết bị, 10 phút (600 điểm), lấy từng điểm. Q2 = 1 thiết bị, cả 100 000 điểm, trung bình theo phút. Chạy 21 lần: lần đầu ghi riêng, 20 lần sau lấy trung vị (cache nóng). CSV đọc tuần tự cả file bằng Python csv (3 lần). Trước khi so tốc độ: kết quả các bên phải khớp.
Thời gian gồm cả chi phí client Python; Influx còn gồm HTTP loopback + Docker. Không so với máy khác.
Retention: bucket raw2 không giới hạn, ghi 2 giờ dữ liệu ngày hôm trước; tổng hợp phút (mean, max) sang bucket agg2 (không giới hạn); đặt raw2 giữ 1 giờ, chờ tới 5 phút, đếm điểm còn trong raw2 và agg2.
"""
import csv, datetime as dt, gzip, io, json, math, os, random, sqlite3, subprocess, sys, tempfile, time, urllib.error, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from chung import Log, phan_vi
log = Log("i10"); kq = {}; tm = tempfile.mkdtemp(prefix="i10_"); C = os.path.join(tm, "d.csv"); S = os.path.join(tm, "d.db")
URL, TOK = "http://127.0.0.1:8096", "lab-token-chi-dung-tren-may-minh"
T0 = int(dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc).timestamp()); TB = [f"LineA_Pump{i:02d}" for i in range(1, 11)]; N = 100_000
def api(p, body=None, m="POST", ct="application/json", nhan="application/csv", nen=False):
    h = {"Authorization": "Token " + TOK, "Content-Type": ct, "Accept": nhan}
    if nen: body = gzip.compress(body, 1); h["Content-Encoding"] = "gzip"
    return urllib.request.urlopen(urllib.request.Request(URL + p, body, h, method=m), timeout=300).read()
def flux(q): return api("/api/v2/query?org=demo", q.encode(), ct="application/vnd.flux")
def hang(b): return [x for x in csv.DictReader(io.StringIO(b.decode().replace("\r", "")))]
def ghi(bucket, dong): api(f"/api/v2/write?org=demo&bucket={bucket}&precision=s", "\n".join(dong).encode(), ct="text/plain", nen=True)
def dc(*a): return subprocess.run(["docker", "compose", *a], cwd=HERE, capture_output=True, text=True)
def cho_len():
    for _ in range(60):
        try: urllib.request.urlopen(URL + "/health", timeout=2); return
        except Exception: time.sleep(1)
def do(f, n=21):
    ds = []
    for _ in range(n): t = time.perf_counter(); r = f(); ds.append((time.perf_counter() - t) * 1000)
    return r, dict(lan_dau_ms=round(ds[0], 2), trung_vi_sau_ms=round(phan_vi(ds[1:], .5), 2), so_lan=n)
dc("down", "-v"); r = dc("up", "-d"); assert r.returncode == 0, r.stderr; cho_len(); time.sleep(5)
rd = random.Random(10); G = {d: [round(60 + i + 8 * math.sin(2 * math.pi * k / 7200) + rd.gauss(0, .3), 1) for k in range(N)] for i, d in enumerate(TB)}
iso = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
t = time.perf_counter()
with open(C, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["time", "device", "temperature_c"])
    for k in range(N):
        s = iso(T0 + k)
        for d in TB: w.writerow([s, d, G[d][k]])
kq["ghi_s"] = {"csv": round(time.perf_counter() - t, 1)}; kq["byte"] = {"csv": os.path.getsize(C)}
t = time.perf_counter(); db = sqlite3.connect(S); db.execute("create table m(device text, t integer, v real)"); db.executemany("insert into m values(?,?,?)", ((d, T0 + k, G[d][k]) for k in range(N) for d in TB)); db.commit(); kq["ghi_s"]["sqlite"] = round(time.perf_counter() - t, 1)
db.execute("vacuum"); kq["byte"]["sqlite_khong_chi_muc"] = os.path.getsize(S); A = T0 + 50_000; D = TB[4]
q1s = lambda: [v for v, in db.execute("select v from m where device=? and t>=? and t<? order by t", (D, A, A + 600))]
q2s = lambda: [round(v, 6) for v, in db.execute("select avg(v) from m where device=? group by t/60 order by t/60", (D,))]
kq["truy_van"] = {}; _, kq["truy_van"]["sqlite_khong_chi_muc_Q1"] = do(q1s); _, kq["truy_van"]["sqlite_khong_chi_muc_Q2"] = do(q2s)
db.execute("create index ix on m(device,t)"); db.commit(); db.execute("vacuum"); kq["byte"]["sqlite_co_chi_muc"] = os.path.getsize(S)
r1s, kq["truy_van"]["sqlite_chi_muc_Q1"] = do(q1s); r2s, kq["truy_van"]["sqlite_chi_muc_Q2"] = do(q2s); log(kq)
t = time.perf_counter(); dong = []
for k in range(N):
    for d in TB: dong.append(f"pump,device={d} temperature_c={G[d][k]} {T0 + k}")
    if len(dong) >= 10000: ghi("raw", dong); dong = []
if dong: ghi("raw", dong)
kq["ghi_s"]["influxdb"] = round(time.perf_counter() - t, 1); dc("restart"); time.sleep(3); cho_len(); time.sleep(60)
tach = lambda: dc("exec", "-T", "influxdb", "sh", "-c", "cd /var/lib/influxdb2/engine; find data -name '*.tsm' -exec cat {} + | wc -c; du -sB1 data | cut -f1; du -sb $(find data -type d -name _series) | cut -f1 | paste -sd+ | bc 2>/dev/null || du -cb $(find data -type d -name _series) | tail -1 | cut -f1; find wal -name '*.wal' -exec cat {} + | wc -c").stdout.split()
for _ in range(60):
    x = tach()
    if int(x[-1]) < 1000: break
    time.sleep(5)
kq["byte"]["influxdb_tsm"], kq["byte"]["influxdb_data_tren_dia"], kq["byte"]["influxdb_wal_con"] = int(x[0]), int(x[1]), int(x[-1]); log("influx tách", x)
du = lambda p: int(dc("exec", "-T", "influxdb", "du", "-sb", p).stdout.split()[0]); kq["byte"]["influxdb_data"] = du("/var/lib/influxdb2/engine/data"); kq["byte"]["influxdb_wal"] = du("/var/lib/influxdb2/engine/wal")
loc = lambda a, b: f'from(bucket:"raw") |> range(start:{iso(a)}, stop:{iso(b)}) |> filter(fn:(r)=> r._measurement=="pump" and r.device=="{D}" and r._field=="temperature_c")'
q1i = lambda: [float(x["_value"]) for x in hang(flux(loc(A, A + 600))) if x.get("_value")]
q2i = lambda: [round(float(x["_value"]), 6) for x in hang(flux(loc(T0, T0 + N) + ' |> aggregateWindow(every:1m, fn:mean, timeSrc:"_start")')) if x.get("_value")]
r1i, kq["truy_van"]["influxdb_Q1"] = do(q1i); r2i, kq["truy_van"]["influxdb_Q2"] = do(q2i)
def q1c():
    a, b = iso(A), iso(A + 600)
    with open(C, newline="") as f: return [float(x[2]) for x in csv.reader(f) if x[1] == D and a <= x[0] < b]
def q2c():
    m = {}
    with open(C, newline="") as f:
        for x in csv.reader(f):
            if x[1] == D: s = m.setdefault(x[0][:16], [0, 0]); s[0] += float(x[2]); s[1] += 1
    return [round(m[k][0] / m[k][1], 6) for k in sorted(m)]
r1c, kq["truy_van"]["csv_Q1"] = do(q1c, 3); r2c, kq["truy_van"]["csv_Q2"] = do(q2c, 3)
gan = lambda a, b: len(a) == len(b) and all(abs(x - y) < 1e-4 for x, y in zip(a, b))
kq["khop"] = {"Q1_so_diem": [len(r1c), len(r1s), len(r1i)], "Q1": gan(r1c, r1s) and gan(r1c, r1i), "Q2_so_diem": [len(r2c), len(r2s), len(r2i)], "Q2": gan(r2c, r2s) and gan(r2c, r2i)}; log(kq)
# retention
org = json.loads(api("/api/v2/orgs?org=demo", None, "GET", nhan="application/json"))["orgs"][0]["id"]
tao = lambda n: json.loads(api("/api/v2/buckets", json.dumps({"orgID": org, "name": n, "retentionRules": [{"type": "expire", "everySeconds": 0, "shardGroupDurationSeconds": 3600}]}).encode(), nhan="application/json"))["id"]
b1, b2 = tao("raw2"), tao("agg2"); h = (int(time.time()) // 3600 - 24) * 3600
ghi("raw2", [f"pump,device={D} temperature_c={G[D][k]} {h + k}" for k in range(7200)])
for fn in ("mean", "max"): flux(f'from(bucket:"raw2") |> range(start:{iso(h)}, stop:{iso(h + 7200)}) |> aggregateWindow(every:1m, fn:{fn}, timeSrc:"_start") |> set(key:"_field", value:"temperature_c_{fn}") |> to(bucket:"agg2", org:"demo")')
dem = lambda b: sum(int(x["_value"]) for x in hang(flux(f'from(bucket:"{b}") |> range(start:{iso(h)}, stop:{iso(h + 7200)}) |> count()')) if x.get("_value"))
R = {"truoc": {"raw": dem("raw2"), "agg": dem("agg2")}}
api(f"/api/v2/buckets/{b1}", json.dumps({"retentionRules": [{"type": "expire", "everySeconds": 3600, "shardGroupDurationSeconds": 3600}]}).encode(), "PATCH", nhan="application/json"); t = time.time()
while time.time() - t < 300 and dem("raw2"): time.sleep(5)
R["sau"] = {"raw": dem("raw2"), "agg": dem("agg2"), "cho_s": round(time.time() - t)}; kq["retention"] = R; log("retention", R); kq["influxdb"] = "influxdb:2.9.1"; dc("down", "-v"); log.luu(kq)
