"""i16 Docker Compose: dựng lại môi trường IIoT từ một file. Thiết kế (viết TRƯỚC khi chạy, 10/12/2026). Dữ liệu giả, tên giả.
Stack: docker-compose.yml cùng thư mục (plc giả, IoT Gateway 3.8.7, Mosquitto 2.0.23, bridge, consumer, InfluxDB 2.9.1);
ThingsBoard 4.4.2 chạy sẵn ở tb/ (một cài đặt có giấy phép; gateway nối qua mạng iiot_tb_default).
Mật khẩu / token InfluxDB sinh ngẫu nhiên mỗi lần chạy, ghi file env tạm .lab.env (đã có trong .gitignore) (không commit, không in ra).

Bốn phép đo, thứ tự cố định, mỗi phép một lần:
 M1 dựng lần đầu (project iiot_i16, volume mới): từ lúc gọi `up -d`, mỗi dịch vụ bao lâu thì "running" / "healthy";
    bao lâu thì có giá trị đầu tiên ở ThingsBoard (thiết bị Sim_PLC_01 do gateway tạo) và ở InfluxDB. Chạy tiếp 60 s.
 M2 mất broker: `stop mosquitto` 15 s rồi `start`; bridge / consumer có tự nối lại không, sau bao lâu có điểm mới
    trong InfluxDB; số điểm trong InfluxDB có ts nằm trong 15 s mất broker (bridge đọc 1 điểm/s).
 M3 tạo lại container (`down` GIỮ volume rồi `up -d`): thời gian tới khi đủ healthy + có giá trị mới ở hai đường;
    số điểm InfluxDB có ts trước lúc `down`: trước và sau khi tạo lại.
 M4 "chuyển sang máy khác" giả lập trên CÙNG một máy (không có IPC thật): project mới iiot_i16_ipc, cùng file Compose, cùng image,
    volume mới; chép dữ liệu InfluxDB từ volume cũ sang trước khi `up`. Đo như M1 + số điểm cũ đọc được ở môi trường mới.
Kết quả thế nào ghi thế ấy. Không đo hiệu năng; số là của lab này trên máy chạy thử.
SỬA SAU LẦN 1 (02:01–02:16, trước khi có số dùng được ở đường ThingsBoard): (1) gateway thiếu gw/.firstlaunch nên chép đè cấu hình mặc định
(máy chủ thingsboard.cloud) và thử nối ra ngoài bằng token giả của lab -> bị từ chối, không có giá trị nào tới ThingsBoard lab;
sửa: thêm gw/.firstlaunch + gateway chỉ ở mạng nội bộ (lab, iiot_lab_tb). (2) `up -d` chờ phụ thuộc healthy rồi mới trả về nên mọi dịch vụ
cùng một mốc; sửa: chạy `up -d` song song với vòng đo. Thiết kế M1–M4 giữ nguyên; số lần 1 bỏ (chỉ ghi trong báo cáo).
"""
import csv, io, json, os, secrets, subprocess, sys, time, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from chung import Log

log = Log("i16")
ENV = os.path.join(HERE, ".lab.env")
TB = "http://127.0.0.1:8090"
DICH_VU = ["plc", "mosquitto", "influxdb", "gateway", "bridge", "consumer"]
TOKEN = None
CFG = {}


def ms(): return int(time.time() * 1000)


def dc(proj, *a, check=True, port=None):
    env = dict(os.environ)
    if port: env["INFLUX_PORT"] = str(port)
    return subprocess.run(["docker", "compose", "-p", proj, "-f", os.path.join(HERE, "docker-compose.yml"), "--env-file", ENV] + list(a),
                          capture_output=True, text=True, check=check, env=env, encoding="utf-8", errors="replace")


def up_nen(proj, port=None):
    env = dict(os.environ)
    if port: env["INFLUX_PORT"] = str(port)
    return subprocess.Popen(["docker", "compose", "-p", proj, "-f", os.path.join(HERE, "docker-compose.yml"), "--env-file", ENV, "up", "-d"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)


def mang_noi_bo():
    if subprocess.run(["docker", "network", "inspect", "iiot_lab_tb"], capture_output=True).returncode != 0:
        subprocess.run(["docker", "network", "create", "--internal", "iiot_lab_tb"], capture_output=True, check=True)
    subprocess.run(["docker", "network", "connect", "--alias", "thingsboard", "iiot_lab_tb", "iiot_tb-thingsboard-1"], capture_output=True)
    # Thiếu file đánh dấu này thì gateway coi là lần chạy đầu và ghi đè gw/ bằng cấu hình mặc định; git không giữ file nên tự tạo.
    open(os.path.join(HERE, "gw", ".firstlaunch"), "a").close()
    i = json.loads(subprocess.run(["docker", "network", "inspect", "iiot_lab_tb"], capture_output=True, text=True).stdout)[0]
    assert i["Internal"] is True
    return sorted(c["Name"] for c in i["Containers"].values())


def tb(method, path, body=None):
    rq = urllib.request.Request(TB + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                headers={"Content-Type": "application/json", **({"X-Authorization": "Bearer " + TOKEN} if TOKEN else {})})
    with urllib.request.urlopen(rq, timeout=15) as r:
        t = r.read(); return json.loads(t) if t else None


def influx_count(port, truoc_ms=None):
    q = 'from(bucket:"iiot") |> range(start: -1d) |> filter(fn:(r) => r._measurement == "temperature")'
    if truoc_ms: q += f' |> filter(fn:(r) => r._time < time(v: {truoc_ms * 1000000}))'
    q += ' |> count()'
    rq = urllib.request.Request(f"http://127.0.0.1:{port}/api/v2/query?org=lab", data=q.encode(), method="POST",
                                headers={"Authorization": "Token " + CFG["INFLUX_TOKEN"], "Content-Type": "application/vnd.flux", "Accept": "application/csv"})
    try:
        txt = urllib.request.urlopen(rq, timeout=10).read().decode()
    except Exception:
        return None
    rows = [r for r in csv.DictReader(io.StringIO(txt)) if r.get("_value")]
    return sum(int(r["_value"]) for r in rows)


def influx_ts(port, a_ms, b_ms):
    q = (f'from(bucket:"iiot") |> range(start: time(v: {a_ms * 1000000}), stop: time(v: {b_ms * 1000000}))'
         ' |> filter(fn:(r) => r._measurement == "temperature") |> keep(columns: ["_time"])')
    rq = urllib.request.Request(f"http://127.0.0.1:{port}/api/v2/query?org=lab", data=q.encode(), method="POST",
                                headers={"Authorization": "Token " + CFG["INFLUX_TOKEN"], "Content-Type": "application/vnd.flux", "Accept": "application/csv"})
    txt = urllib.request.urlopen(rq, timeout=10).read().decode()
    return len([r for r in csv.DictReader(io.StringIO(txt)) if r.get("_time")])


def tb_latest():
    try:
        d = tb("GET", "/api/tenant/devices?deviceName=Sim_PLC_01")
        v = tb("GET", f"/api/plugins/telemetry/DEVICE/{d['id']['id']}/values/timeseries?keys=temperature_c")
        return int(v["temperature_c"][0]["ts"])
    except Exception:
        return None


def trang_thai(proj):
    out = dc(proj, "ps", "-a", "--format", "json", check=False).stdout.strip()
    rows = [json.loads(x) for x in out.splitlines() if x.strip()] if not out.startswith("[") else json.loads(out)
    return {r["Service"]: (r.get("State"), r.get("Health") or "") for r in rows}


def cho_san_sang(proj, t0, port, sau_ms, gioi_han=240):
    """Đo: mỗi dịch vụ running / healthy sau bao lâu; giá trị đầu tiên ở TB và InfluxDB có ts > sau_ms."""
    kq = {s: {"running_s": None, "healthy_s": None} for s in DICH_VU}; tb_s = ifx_s = None
    while time.time() - t0 < gioi_han:
        st = trang_thai(proj); now = round(time.time() - t0, 1)
        for s, (state, health) in st.items():
            if s in kq:
                if state == "running" and kq[s]["running_s"] is None: kq[s]["running_s"] = now
                if health == "healthy" and kq[s]["healthy_s"] is None: kq[s]["healthy_s"] = now
        if tb_s is None:
            ts = tb_latest()
            if ts and ts > sau_ms: tb_s = now
        if ifx_s is None:
            try:
                if influx_ts(port, sau_ms, ms() + 60000) > 0: ifx_s = now
            except Exception:
                pass
        if tb_s is not None and ifx_s is not None and all(v["running_s"] is not None for v in kq.values()):
            break
        time.sleep(0.5)
    return {"dich_vu": kq, "gia_tri_dau_thingsboard_s": tb_s, "gia_tri_dau_influxdb_s": ifx_s}


def stat_logs(proj, svc):
    out = dc(proj, "logs", "--no-color", svc, check=False).stdout
    return [l.split("| ", 1)[-1].strip() for l in out.splitlines() if "MQTT_" in l or "STAT" in l]


def main():
    global TOKEN
    CFG.update({"INFLUX_PASSWORD": secrets.token_urlsafe(18), "INFLUX_TOKEN": secrets.token_urlsafe(32)})
    os.makedirs(os.path.dirname(ENV), exist_ok=True)
    with open(ENV, "w", encoding="utf-8") as f:
        f.write("".join(f"{k}={v}\n" for k, v in CFG.items()))
    TOKEN = tb("POST", "/api/auth/login", {"username": "tenant@thingsboard.org", "password": "tenant"})["token"]
    try:
        gw = tb("GET", "/api/tenant/devices?deviceName=Sim_Gateway_i16")
    except Exception:
        gw = tb("POST", "/api/device?accessToken=Sim_Gateway_i16_lab_token", {"name": "Sim_Gateway_i16", "type": "gateway", "additionalInfo": {"gateway": True}})
    log("gateway device", gw["id"]["id"]); log("mạng iiot_lab_tb (internal)", mang_noi_bo())
    for p in ("iiot_i16", "iiot_i16_ipc"):
        dc(p, "down", "-v", check=False)          # volume của lần chạy trước (nếu có) — lab, dữ liệu giả
    res = {}
    dc("iiot_i16", "build")   # app.py đổi thì phải dựng lại ảnh; làm trước mốc đo M1

    # M1
    t0 = time.time(); m0 = ms(); up = up_nen("iiot_i16")
    res["M1_dung_lan_dau"] = cho_san_sang("iiot_i16", t0, 8096, m0); up.wait(); log("M1", res["M1_dung_lan_dau"])
    time.sleep(60)
    res["M1_dung_lan_dau"]["diem_influx_sau_60s"] = influx_count(8096)

    # M2
    a = ms(); dc("iiot_i16", "stop", "mosquitto"); time.sleep(15); b = ms(); dc("iiot_i16", "start", "mosquitto")
    t_start = time.time(); moi = None
    while time.time() - t_start < 120:
        if influx_ts(8096, b, ms() + 60000) > 0: moi = round(time.time() - t_start, 1); break
        time.sleep(0.5)
    time.sleep(20)
    res["M2_mat_broker"] = {"mat_s": round((b - a) / 1000, 1), "diem_moi_influx_sau_s": moi,
                            "diem_influx_trong_luc_mat": influx_ts(8096, a, b), "diem_ky_vong_neu_khong_mat": round((b - a) / 1000),
                            "bridge_log": stat_logs("iiot_i16", "bridge")[-6:], "consumer_log": stat_logs("iiot_i16", "consumer")[-6:]}
    log("M2", res["M2_mat_broker"])

    # M3
    c_down = ms(); truoc = influx_count(8096, c_down)
    dc("iiot_i16", "down")
    t0 = time.time(); m0 = ms(); up = up_nen("iiot_i16")
    r = cho_san_sang("iiot_i16", t0, 8096, m0); up.wait(); time.sleep(10)
    r.update({"diem_cu_truoc_down": truoc, "diem_cu_sau_up": influx_count(8096, c_down)})
    res["M3_tao_lai_container"] = r; log("M3", r)

    # M4
    time.sleep(20); tong_cu = influx_count(8096); moc = ms()
    dc("iiot_i16", "down")
    dc("iiot_i16_ipc", "create", port=8097)                         # tạo volume / container, chưa chạy
    cp = subprocess.run(["docker", "run", "--rm", "-v", "iiot_i16_influx-data:/from:ro", "-v", "iiot_i16_ipc_influx-data:/to", "alpine:3.20",
                         "sh", "-c", "cp -a /from/. /to/"], capture_output=True, text=True)
    if cp.returncode != 0:
        cp = subprocess.run(["docker", "run", "--rm", "-v", "iiot_i16_influx-data:/from:ro", "-v", "iiot_i16_ipc_influx-data:/to", "influxdb:2.9.1",
                             "sh", "-c", "cp -a /from/. /to/"], capture_output=True, text=True)
    t0 = time.time(); m0 = ms(); up = up_nen("iiot_i16_ipc", port=8097)
    r = cho_san_sang("iiot_i16_ipc", t0, 8097, m0); up.wait(); time.sleep(10)
    r.update({"chep_volume_influx": cp.returncode == 0, "diem_o_moi_truong_cu": tong_cu, "diem_cu_doc_duoc_o_moi_truong_moi": influx_count(8097, moc)})
    res["M4_moi_truong_moi_cung_may"] = r; log("M4", r)
    dc("iiot_i16_ipc", "down", port=8097)

    log.luu({"stack": "plc giả + tb-gateway 3.8.7 + mosquitto 2.0.23 + bridge/consumer (python 3.12, pymodbus 3.16.3, paho-mqtt 2.1.0) + influxdb 2.9.1; ThingsBoard 4.4.2 ở stack riêng",
             "may": "máy chạy thử (Docker Desktop, WSL2); M4 là môi trường mới trên CÙNG máy, không phải IPC thật", **res})


if __name__ == "__main__":
    main()
