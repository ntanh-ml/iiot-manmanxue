"""i18 Ghép toàn tuyến + 3 ca hỏng. Thiết kế (viết TRƯỚC khi chạy, 10/12/2026). Dữ liệu giả, tên giả, chỉ mạng nội bộ / 127.0.0.1.
Stack: docker-compose.yml cùng thư mục (plc giả có số thứ tự, IoT Gateway 3.8.7, Mosquitto, bridge, consumer, InfluxDB) + ThingsBoard 4.4.2
ở tb/ (gateway nối qua mạng nội bộ iiot_lab_tb như i16). Thiết bị trên ThingsBoard: Sim_PLC_i18 (gateway tạo).
Thứ tự cố định, mỗi ca một lần, giữa các ca chờ hệ thống về bình thường (kiểm lại M0 rút gọn trước mỗi ca):
 M0 đường chuẩn 40 s: ghép hai đường theo plc_seq (số thứ tự thanh ghi HR1): cùng số thứ tự thì nhiệt độ có bằng nhau không,
    giờ đo hai đường lệch bao nhiêu (gateway và bridge đọc riêng nên lệch < 1 s là bình thường); mỗi đường thiếu số thứ tự nào.
 M1 đứt đường lên của gateway 30 s (`docker network disconnect iiot_lab_tb <gateway>`), nguồn vẫn đo: lúc cuối 30 s, giá trị mới nhất trên
    ThingsBoard cũ bao nhiêu giây (phải thấy "dữ liệu cũ"); nối lại -> sau bao lâu ThingsBoard có lại mẫu mới;
    các số thứ tự đo trong 30 s đó có tới ThingsBoard sau không, giữ ts gốc không (ts nằm trong cửa sổ), thiếu / trùng bao nhiêu.
 M2 lệch giờ nguồn +300 s trong 30 s (chỉ bridge = "đồng hồ thiết bị" của nhánh MQTT; mạng bình thường): số điểm có cờ time_suspect trong
    và ngoài cửa sổ; nhánh gateway (ThingsBoard tự đóng dấu giờ đọc) có bị ảnh hưởng không.
 M3 tăng tải: nhánh MQTT 1 -> 300 tin/s trong 20 s rồi về 1: trễ (giờ ghi - ts nguồn) p50 / max theo từng giây, hàng đợi
    (msg_seq đã gửi - msg_seq đã ghi) lớn nhất, bao lâu sau khi hết tải thì trễ p50 < 1 s; thiếu / trùng msg_seq.
Kết quả thế nào ghi thế ấy. Số là của lab này trên máy chạy thử, không phải hiệu năng sản phẩm.
"""
import csv, io, json, os, secrets, subprocess, sys, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from chung import Log

log = Log("i18")
ENV = os.path.join(HERE, ".lab.env")
TB = "http://127.0.0.1:8090"; TOKEN = None; CFG = {}; PROJ = "iiot_i18"; PORT = 8098


def ms(): return int(time.time() * 1000)


def iso_ms(s):
    from datetime import datetime
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() * 1000)


def dc(*a, check=True):
    env = dict(os.environ); env["INFLUX_PORT"] = str(PORT)
    return subprocess.run(["docker", "compose", "-p", PROJ, "-f", os.path.join(HERE, "docker-compose.yml"), "--env-file", ENV] + list(a),
                          capture_output=True, text=True, check=check, env=env, encoding="utf-8", errors="replace")


def tb(method, path, body=None):
    rq = urllib.request.Request(TB + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                headers={"Content-Type": "application/json", **({"X-Authorization": "Bearer " + TOKEN} if TOKEN else {})})
    with urllib.request.urlopen(rq, timeout=15) as r:
        t = r.read(); return json.loads(t) if t else None


def flux(q):
    rq = urllib.request.Request(f"http://127.0.0.1:{PORT}/api/v2/query?org=lab", data=q.encode(), method="POST",
                                headers={"Authorization": "Token " + CFG["INFLUX_TOKEN"], "Content-Type": "application/vnd.flux", "Accept": "application/csv"})
    return [r for r in csv.DictReader(io.StringIO(urllib.request.urlopen(rq, timeout=30).read().decode())) if r.get("_time")]


def ifx(a, b):
    """Điểm InfluxDB có ts trong [a, b): {_time, quality, plc_seq, msg_seq, temperature_c, recv_ms}."""
    q = (f'from(bucket:"iiot") |> range(start: time(v: {a * 1000000}), stop: time(v: {b * 1000000}))'
         ' |> filter(fn:(r) => r._measurement == "temperature") |> pivot(rowKey:["_time","quality"], columnKey:["_field"], valueColumn:"_value")')
    out = []
    for r in flux(q):
        out.append({"ts": r["_time"], "quality": r["quality"], "plc_seq": int(r["plc_seq"]), "msg_seq": int(r["msg_seq"]),
                    "temp": float(r["temperature_c"]), "recv_ms": int(r["recv_ms"])})
    return out


def tbts(dev, a, b):
    v = tb("GET", f"/api/plugins/telemetry/DEVICE/{dev}/values/timeseries?keys=seq,temperature_c&startTs={a}&endTs={b}&limit=100000&orderBy=ASC")
    s = {int(x["ts"]): int(float(x["value"])) for x in v.get("seq", [])}; t = {int(x["ts"]): float(x["value"]) for x in v.get("temperature_c", [])}
    return [(ts, s[ts], t.get(ts)) for ts in sorted(s)]


def tb_moi_nhat(dev):
    v = tb("GET", f"/api/plugins/telemetry/DEVICE/{dev}/values/timeseries?keys=seq")
    return int(v["seq"][0]["ts"]) if v.get("seq") else None


def ctl(d):
    dc("exec", "-T", "mosquitto", "mosquitto_pub", "-q", "1", "-t", "demo/ctl", "-m", json.dumps(d))


def stat(svc, a):
    out = dc("logs", "--no-color", svc, check=False).stdout; rows = []
    for l in out.splitlines():
        l = l.split("| ", 1)[-1].strip()
        if l.startswith("STAT"):
            p = l.split(); t = int(p[2])
            if t >= a: rows.append({"t": t, **{k: int(v) for k, v in (x.split("=") for x in p[3:])}})
    return rows


def thieu_trung(seqs, a, b):
    s = list(seqs); u = set(s)
    return {"so_mau": len(s), "thieu": [x for x in range(a, b + 1) if x not in u], "trung": len(s) - len(u)}


def dem_m3(I, a, gui_cuoi, da_xa=True):
    """Đếm M3 theo giờ NHẬN (recv_ms >= a), không theo ts nguồn: điểm M2 có ts lệch +300 s nên lọc theo ts sẽ kéo nhầm chúng vào.
    Khoảng đếm: từ ngay sau tin cuối nhận trước a, tới gui_cuoi = msg_seq cuối bridge báo đã gửi, để mất ở hai đầu cũng hiện ra.
    da_xa=False (hết giờ chờ mà hàng đợi chưa rút hết): chỉ đếm tới tin cuối đã ghi, phần sau ghi ở 'chua_toi_kho', KHÔNG gọi là mất.
    'trung' chỉ là trùng trong dữ liệu ĐÃ LƯU."""
    truoc = [x["msg_seq"] for x in I if x["recv_ms"] < a]
    I = [x for x in I if x["recv_ms"] >= a]; s = [x["msg_seq"] for x in I]
    tu = max(truoc) + 1 if truoc else min(s); den = max(max(s), gui_cuoi) if da_xa else max(s)
    tre = sorted(x["recv_ms"] - iso_ms(x["ts"]) for x in I); q = lambda p: tre[min(len(tre) - 1, int(p * len(tre)))]
    return {"msg_seq": {"tu": tu, "den": den, **thieu_trung(s, tu, den), "chua_toi_kho": max(0, gui_cuoi - den)},
            "tre_nhan_ms": {"p50": q(.5), "p95": q(.95), "max": tre[-1]}, "time_suspect_do_hang_doi": sum(x["quality"] == "time_suspect" for x in I)}


def main():
    global TOKEN
    CFG.update({"INFLUX_PASSWORD": secrets.token_urlsafe(18), "INFLUX_TOKEN": secrets.token_urlsafe(32)})
    os.makedirs(os.path.dirname(ENV), exist_ok=True)
    with open(ENV, "w", encoding="utf-8") as f: f.write("".join(f"{k}={v}\n" for k, v in CFG.items()))
    TOKEN = tb("POST", "/api/auth/login", {"username": "tenant@thingsboard.org", "password": "tenant"})["token"]
    try: tb("GET", "/api/tenant/devices?deviceName=Sim_Gateway_i18")
    except Exception: tb("POST", "/api/device?accessToken=Sim_Gateway_i18_lab_token", {"name": "Sim_Gateway_i18", "type": "gateway", "additionalInfo": {"gateway": True}})
    if subprocess.run(["docker", "network", "inspect", "iiot_lab_tb"], capture_output=True).returncode != 0:
        subprocess.run(["docker", "network", "create", "--internal", "iiot_lab_tb"], check=True, capture_output=True)
    subprocess.run(["docker", "network", "connect", "--alias", "thingsboard", "iiot_lab_tb", "iiot_tb-thingsboard-1"], capture_output=True)
    # Thiếu file đánh dấu này thì gateway coi là lần chạy đầu và ghi đè gw/ bằng cấu hình mặc định; git không giữ file nên tự tạo.
    open(os.path.join(HERE, "gw", ".firstlaunch"), "a").close()
    dc("down", "-v", check=False); dc("up", "-d", "--build")   # --build: thiếu nó thì compose dùng lại ảnh iiot_i18 cũ, sửa app.py không có tác dụng
    gw = json.loads(dc("ps", "--format", "json", "gateway").stdout.splitlines()[0])["Name"]
    t_moi = time.time(); dev = None
    while time.time() - t_moi < 120 and dev is None:
        try: dev = tb("GET", "/api/tenant/devices?deviceName=Sim_PLC_i18")["id"]["id"]
        except Exception: time.sleep(1)
    log("lên", {"gateway": gw, "thiet_bi_tb": dev}); time.sleep(15)
    res = {}

    # M0
    a = ms(); time.sleep(40); b = ms(); time.sleep(5)
    T = tbts(dev, a, b); I = [x for x in ifx(a, b) if x["quality"] == "ok"]
    ti = {x["plc_seq"]: x for x in I}; tt = {s: (ts, v) for ts, s, v in T}
    chung = sorted(set(ti) & set(tt))
    lo, hi = min(min(ti), min(tt)), max(max(ti), max(tt))
    res["M0_duong_chuan"] = {"so_thu_tu_chung": len(chung), "nhiet_do_khac": sum(1 for s in chung if abs(ti[s]["temp"] - tt[s][1]) > 1e-6),
                             "lech_gio_do_ms_tb": round(sum(abs(iso_ms(ti[s]["ts"]) - tt[s][0]) for s in chung) / max(1, len(chung))),
                             "tb": thieu_trung([s for _, s, _ in T], lo, hi), "influx": thieu_trung([x["plc_seq"] for x in I], lo, hi)}
    log("M0", res["M0_duong_chuan"])

    # M1
    a = ms(); subprocess.run(["docker", "network", "disconnect", "iiot_lab_tb", gw], check=True, capture_output=True)
    time.sleep(30); tuoi = round((ms() - (tb_moi_nhat(dev) or a)) / 1000, 1); b = ms()
    subprocess.run(["docker", "network", "connect", "iiot_lab_tb", gw], check=True, capture_output=True)
    t_noi = time.time(); lai = None
    while time.time() - t_noi < 180:
        n = tb_moi_nhat(dev)
        if n and n > b: lai = round(time.time() - t_noi, 1); break
        time.sleep(0.5)
    time.sleep(20)
    T = tbts(dev, a, b); I = ifx(a, b)
    s_do = sorted({x["plc_seq"] for x in I})          # số thứ tự nguồn đã đo trong cửa sổ (nhánh MQTT không bị đứt)
    res["M1_dut_duong_len_gateway"] = {"dut_s": round((b - a) / 1000, 1), "tuoi_gia_tri_tb_cuoi_cua_so_s": tuoi, "tb_co_mau_moi_sau_s": lai,
                                       "so_thu_tu_nguon_trong_cua_so": len(s_do),
                                       "tb_bu_ve": thieu_trung([s for _, s, _ in T], s_do[0], s_do[-1]) if s_do else None,
                                       "ts_tb_trong_cua_so": all(a <= ts < b for ts, _, _ in T)}
    log("M1", res["M1_dut_duong_len_gateway"])

    # M2
    time.sleep(10); a = ms(); ctl({"skew_s": 300}); time.sleep(30); ctl({"skew_s": 0}); b = ms(); time.sleep(10)
    I = ifx(a - 20000, b + 400000)
    trong = [x for x in I if a <= x["recv_ms"] < b]; ngoai = [x for x in I if not (a <= x["recv_ms"] < b)]
    T = tbts(dev, a, b)
    res["M2_lech_gio_nguon"] = {"lech_s": 300, "cua_so_s": round((b - a) / 1000, 1),
                                "trong_cua_so": {"so_diem": len(trong), "time_suspect": sum(x["quality"] == "time_suspect" for x in trong)},
                                "ngoai_cua_so": {"so_diem": len(ngoai), "time_suspect": sum(x["quality"] == "time_suspect" for x in ngoai)},
                                "tb_mau_trong_cua_so": len(T), "tb_ts_trong_cua_so": all(a <= ts < b for ts, _, _ in T)}
    log("M2", res["M2_lech_gio_nguon"])

    # M3
    time.sleep(10); a = ms(); ctl({"rate_hz": 300}); time.sleep(20); ctl({"rate_hz": 1}); b = ms()
    t_het = time.time(); hoi = None
    while time.time() - t_het < 900:   # lần 10/12 mất 290,9 s; hạn 300 s cũ quá sát, chạy chậm hơn chút là hết giờ
        time.sleep(2)
        # Rút hết hàng đợi = bên nhận đã ghi kịp số thứ tự mới nhất của bên gửi. (Trước 25/12/2026 dùng "dưới 5 điểm / giây":
        # máy bận thì bên nhận chỉ ghi được chừng đó dù hàng đợi còn hàng nghìn tin, phép đo dừng sớm và đếm nhầm thành thiếu.)
        g, r = stat("bridge", ms() - 5000), stat("consumer", ms() - 3000)
        if g and r and g[-1]["msg_seq"] - r[-1]["msg_seq_cuoi"] <= 3: hoi = round(time.time() - t_het, 1); break
    gui_cuoi = max((x["msg_seq"] for x in stat("bridge", a)), default=0); time.sleep(5)
    sc = stat("consumer", a - 2000); sb = {x["t"] // 1000: x["msg_seq"] for x in stat("bridge", a - 2000)}
    hang_doi = [sb.get(x["t"] // 1000, sb.get(x["t"] // 1000 - 1, 0)) - x["msg_seq_cuoi"] for x in sc if (x["t"] // 1000) in sb or (x["t"] // 1000 - 1) in sb]
    I = ifx(a - 5000, ms() + 1000)
    res["M3_tang_tai"] = {"tai_tin_moi_s": 300, "thoi_gian_s": round((b - a) / 1000, 1),
                          "tre_theo_giay": [{"giay": round((x["t"] - a) / 1000), "n": x["n"], "p50_ms": x["tre_p50"], "max_ms": x["tre_max"]} for x in sc],
                          "hang_doi_lon_nhat": max(hang_doi) if hang_doi else None, "hoi_phuc_sau_het_tai_s": hoi,
                          "loi_ghi_influx": sc[-1]["loi_ghi"] - sc[0]["loi_ghi"] if sc and "loi_ghi" in sc[0] else None, **dem_m3(I, a, gui_cuoi, hoi is not None)}
    log("M3", {k: v for k, v in res["M3_tang_tai"].items() if k != "tre_theo_giay"})
    dc("down")
    log.luu({"stack": "plc giả (HR1 số thứ tự) + tb-gateway 3.8.7 + mosquitto 2.0.23 + bridge/consumer (python 3.12) + influxdb 2.9.1; ThingsBoard 4.4.2 stack riêng, mạng nội bộ",
             "dung_sai_gio_s": 5, **res})


if __name__ == "__main__":
    main()
