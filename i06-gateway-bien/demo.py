"""i06 Gateway biên. Thiết kế (viết TRƯỚC khi chạy, 9/12/2026). Dữ liệu giả, tên giả, mạng Docker nội bộ.
Lab: plc = Sim_PLC_01 (Modbus TCP, thanh ghi 0 = nhiệt độ x10, số nguyên) · lo = Sim_Furnace_01 (OPC UA, biến Temperature, Double, °C)
-> ThingsBoard IoT Gateway 3.8.7 (image thingsboard/tb-gateway:3.8.7, Apache 2.0), connector Modbus (đọc 1 s) + OPC UA (subscription)
-> MQTT tới Mosquitto 2.0.23 ĐÓNG VAI ThingsBoard (gateway gửi đúng các chủ đề v1/gateway/... như khi nối ThingsBoard).
Không có ThingsBoard trong demo này, nên không có phần "nền tảng hiển thị".
demo.py nghe Mosquitto qua 127.0.0.1:1897 (phiên bền, QoS 1, không mất tin khi broker khởi động lại vì broker bật persistence).
Giá trị thật của nguồn: mỗi lần đổi, nguồn in một dòng GT (ts ms, giá trị); đọc lại từ `docker logs`.

Ba phép đo, thứ tự cố định:
 M1 bình thường 60 s: chủ đề và dạng tin gateway gửi; mỗi thiết bị bao nhiêu mẫu; khóa nào; temperature_c của Modbus = số thô / 10 không
    (so với GT tại thời điểm ts của mẫu: GT mới nhất có ts_gt <= ts + 50 ms); OPC UA giữ nguyên giá trị không; có gửi đơn vị không.
 M2 tắt nguồn Modbus 30 s (`docker stop plc`), rồi bật lại, chờ 40 s: trong 30 s đó mỗi thiết bị có bao nhiêu mẫu (ts trong cửa sổ);
    khoảng trống lớn nhất của Sim_PLC_01; tuổi giá trị cuối (lúc hết cửa sổ) của từng thiết bị; gateway có gửi tin gì khác không;
    bật lại sau bao lâu thì có mẫu Modbus mới; mẫu có ts nằm trong cửa sổ có tới sau không (gửi bù).
 M3 tắt broker 30 s (`docker stop mosquitto`, mất đường lên), rồi bật lại, chờ 60 s: nguồn vẫn chạy; đếm mẫu có ts trong cửa sổ
    tới SAU khi broker trở lại (gateway giữ trong bộ nhớ đệm "memory" rồi gửi bù?), trễ tới bao lâu, có trùng không, thứ tự ts.
Cấu hình connector (chu kỳ đọc 1 s, thử nối lại 3 lần cách 1 s rồi chờ 5 s) là của lab, ghi trong gw/*.json.
Kết quả thế nào ghi thế ấy.
SỬA SAU LẦN 1 (16:42, trước khi có số dùng được): lần 1 không có telemetry nào trước M3. Nguyên nhân (đọc mã tb_device_mqtt.py trong image):
khi nối, gateway gửi RPC "getSessionLimits" lên v1/devices/me/rpc/request/<id> và chờ nền tảng trả lời mới gửi dữ liệu; Mosquitto không trả lời.
Sửa: demo.py đóng vai phần đó của nền tảng, trả {"maxPayloadSize": 65536, "maxInflightMessages": 100, "rateLimits": {}} (= không đặt giới hạn tốc độ)
trên v1/devices/me/rpc/response/<id>. Thiết kế M1–M3 giữ nguyên; số lần 1 bỏ, chỉ ghi lại trong báo cáo.
"""
import json, os, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from chung import Log
import paho.mqtt.client as mqtt
from paho.mqtt.packettypes import PacketTypes
from paho.mqtt.properties import Properties

log = Log("i06")
DC = ["docker", "compose", "-f", os.path.join(HERE, "docker-compose.yml")]
def dc(*a, check=True): return subprocess.run(DC + list(a), capture_output=True, text=True, check=check)
def ms(): return int(time.time() * 1000)

TRA_LOI = {"maxPayloadSize": 65536, "maxInflightMessages": 100, "rateLimits": {}}; tra_loi = []
nhan, khac, khoa = [], [], threading.Lock()   # nhan: (t_nhan_ms, dev, ts, values); khac: (t_nhan_ms, topic, payload)
def on_msg(c, u, m):
    t = ms(); p = m.payload.decode("utf-8", "replace")
    with khoa:
        if m.topic == "v1/gateway/telemetry":
            for dev, ds in json.loads(p).items():
                for d in (ds if isinstance(ds, list) else [ds]):
                    nhan.append((t, dev, d.get("ts"), d.get("values", d)))
        else:
            khac.append((t, m.topic, p[:400]))
    if m.topic.startswith("v1/devices/me/rpc/request/") and "getSessionLimits" in p:
        c.publish("v1/devices/me/rpc/response/" + m.topic.rsplit("/", 1)[1], json.dumps(TRA_LOI), qos=1); tra_loi.append(t)

def gt():
    out = {}
    for sv in ("plc", "lo"):
        for l in dc("logs", "--no-log-prefix", sv).stdout.splitlines():
            if l.startswith("GT "):
                d = json.loads(l[3:]); out.setdefault(d["dev"], []).append((d["ts"], d.get("raw", d.get("v"))))
    return out

def gt_tai(lst, ts):
    v = None
    for a, b in lst:
        if a <= ts + 50: v = b
        else: break
    return v

def mau(dev, a, b, sau=None):
    with khoa: return [x for x in nhan if x[1] == dev and a <= x[2] < b and (sau is None or x[0] >= sau)]

def khoang_trong(dev, a, b):
    ts = sorted(x[2] for x in nhan if x[1] == dev and a - 5000 <= x[2] <= b + 60000)
    return max((q - p for p, q in zip(ts, ts[1:])), default=None)

log("dựng lab"); dc("down", "-v", check=False); r = dc("up", "-d", "--build", check=False); log(r.stdout[-300:], r.stderr[-600:])
c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="i06_nghe", protocol=mqtt.MQTTv5)
c.on_message = on_msg
pr = Properties(PacketTypes.CONNECT); pr.SessionExpiryInterval = 3600
c.on_connect = lambda c, u, f, rc, p: c.subscribe([("v1/gateway/#", 1), ("v1/devices/me/#", 1)])
c.reconnect_delay_set(1, 2)
for _ in range(30):
    try: c.connect("127.0.0.1", 1897, clean_start=False, properties=pr); break
    except OSError: time.sleep(1)
c.loop_start()
t_cho = time.time()
while time.time() - t_cho < 120 and not ({"Sim_PLC_01", "Sim_Furnace_01"} <= {x[1] for x in nhan}): time.sleep(1)
log("có dữ liệu cả hai thiết bị sau", round(time.time() - t_cho, 1), "s")
time.sleep(5)
KQ = {"phien_ban": {"gateway": "thingsboard/tb-gateway:3.8.7 (+ pymodbus 3.9.2, asyncua 1.1.5 cài sẵn: Dockerfile.gw)", "broker": "eclipse-mosquitto:2.0.23", "nguon": "python:3.12-slim + pymodbus 3.16.3 + asyncua 2.2.0"}}

# M1
a = ms(); time.sleep(60); b = ms(); G = gt()
m1 = {}
for dev in ("Sim_PLC_01", "Sim_Furnace_01"):
    xs = mau(dev, a, b); dung = 0; vd = None
    for t, _, ts, v in xs:
        g = gt_tai(G.get(dev, []), ts)
        if dev == "Sim_PLC_01":
            ok = g is not None and v.get("temperature_raw") == g and abs(v.get("temperature_c", -1) - g / 10) < 1e-9
            vd = vd or {"so_tho_nguon": g, "gateway_gui": v}
        else:
            ok = g is not None and v.get("temperature_c") == g; vd = vd or {"nguon": g, "gateway_gui": v}
        dung += ok
    m1[dev] = dict(mau=len(xs), khop_nguon=dung, khoa=sorted({k for x in xs for k in x[3]}), vi_du=vd, tre_ms_p50=sorted(t - ts for t, _, ts, _ in xs)[len(xs) // 2] if xs else None)
m1["chu_de_khac"] = sorted({tp for _, tp, _ in khac}); m1["co_don_vi_trong_tin"] = any("unit" in json.dumps(x[3]).lower() for x in nhan)
KQ["M1_binh_thuong_60s"] = m1; log("M1", m1)
with khoa: KQ["vi_du_tin"] = next((json.dumps({x[1]: [{"ts": x[2], "values": x[3]}]}, ensure_ascii=False) for x in nhan if x[1] == "Sim_PLC_01"), None)

# M2
n_khac = len(khac); a = ms(); dc("stop", "plc"); log("M2 tắt plc"); time.sleep(30); b = ms()
tuoi = {dev: (b - max((x[2] for x in nhan if x[1] == dev), default=0)) for dev in ("Sim_PLC_01", "Sim_Furnace_01")}
dc("start", "plc"); log("M2 bật plc"); t_bat = ms(); moi = None
while ms() - t_bat < 40000:
    xs = [x for x in nhan if x[1] == "Sim_PLC_01" and x[2] > t_bat]
    if xs and moi is None: moi = min(x[2] for x in xs) - t_bat
    time.sleep(0.5)
with khoa: k2 = [(t - a, tp, p) for t, tp, p in khac[n_khac:]]
KQ["M2_mat_nguon_modbus_30s"] = dict(mau_trong_cua_so={d: len(mau(d, a, b)) for d in ("Sim_PLC_01", "Sim_Furnace_01")},
    khoang_trong_lon_nhat_ms={d: khoang_trong(d, a, b) for d in ("Sim_PLC_01", "Sim_Furnace_01")},
    tuoi_gia_tri_cuoi_luc_het_cua_so_ms=tuoi, modbus_co_mau_moi_sau_khi_bat_ms=moi,
    mau_trong_cua_so_toi_sau={d: len(mau(d, a, b, sau=b)) for d in ("Sim_PLC_01", "Sim_Furnace_01")}, tin_khac_gateway_gui=k2[:12])
log("M2", KQ["M2_mat_nguon_modbus_30s"])

# M3
time.sleep(5); a = ms(); dc("stop", "mosquitto"); log("M3 tắt broker"); time.sleep(30); b = ms(); dc("start", "mosquitto"); log("M3 bật broker")
time.sleep(60); G = gt()
m3 = {}
for dev in ("Sim_PLC_01", "Sim_Furnace_01"):
    xs = mau(dev, a, b); tre = sorted(t - ts for t, _, ts, _ in xs)
    nguon = len([1 for ts, _ in G.get(dev, []) if a <= ts < b])
    m3[dev] = dict(nguon_doi_trong_cua_so=nguon, mau_ts_trong_cua_so_da_toi=len(xs), so_ts_khac_nhau=len({x[2] for x in xs}),
                   toi_sau_khi_broker_tro_lai=len([x for x in xs if x[0] >= b]), tre_toi_ms_min=tre[0] if tre else None, tre_toi_ms_max=tre[-1] if tre else None,
                   dung_thu_tu_ts=[x[2] for x in xs] == sorted(x[2] for x in xs))
KQ["M3_mat_duong_len_30s"] = m3; log("M3", m3)
KQ["lan_tra_loi_getSessionLimits"] = len(tra_loi)
KQ["gateway_log_cuoi"] = dc("logs", "--no-log-prefix", "--tail", "25", "gateway").stdout[-2500:]
c.loop_stop(); c.disconnect(); dc("down", "-v", check=False); log("đã tắt lab")
log.luu(KQ); os._exit(0)
