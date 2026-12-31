"""i12 Thiết kế cảnh báo. Thiết kế (viết TRƯỚC khi chạy, 10/12/2026). Dữ liệu giả, tên giả, chỉ 127.0.0.1.
Lab: ThingsBoard CE 4.4.2 riêng (127.0.0.1:8090 / MQTT 1884). Cảnh báo bằng "alarm rules" trong device profile.

Ba device profile, ba thiết bị nhận CÙNG MỘT dãy nhiệt độ (gửi song song, 1 mẫu / giây, thời gian thực):
 P1 một ngưỡng        : tạo khi temperature_c > 80; giải trừ khi <= 80.
 P2 hai ngưỡng (遲滯)  : tạo khi > 80; giải trừ khi < 75.
 P3 hai ngưỡng + trễ   : tạo khi > 80 liên tục 30 s (spec DURATION); giải trừ khi < 75.
Dãy 330 s (seed 2212, cố định, đặt TRƯỚC khi chạy):
 0–120 s  dao động quanh ngưỡng: 80 + nhiễu đều ±1,5 (chattering)
 120–130 s gai ngắn 86 (10 s)        130–200 s về 77 ± 0,5
 200–300 s tăng dần 81 → 88 (kéo dài); trong đó 240–260 s KHÔNG gửi mẫu (mất mẫu giữa cửa sổ)
 300–330 s về 70 (để giải trừ)
Phép đo (đọc từ API alarm sau khi gửi xong + chờ 10 s):
 M1 số lần tạo / giải trừ cảnh báo của mỗi profile (toàn dãy và riêng đoạn 0–120 s).
 M2 gai ngắn 120–130 s có tạo cảnh báo ở P3 không.
 M3 đoạn tăng kéo dài: cảnh báo đầu tiên trong đoạn 200–300 s xuất hiện sau mẫu vượt 80 đầu tiên của đoạn bao lâu (mỗi profile).
 M4 mất mẫu 240–260 s: P3 có tính khoảng không có dữ liệu vào thời gian "liên tục" không (so mốc tạo với mốc 30 s kể từ lần vượt đầu).
 M5 xác nhận ≠ giải trừ: xác nhận (ack) cảnh báo đang mở của P2 lúc ~280 s → trạng thái vẫn ACTIVE_ACK cho tới khi giá trị < 75.
Ngưỡng 80 / 75, trễ 30 s là số luyện tập do lab đặt. Kết quả thế nào ghi thế ấy.
"""
import json, os, random, sys, threading, time, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from chung import Log
import paho.mqtt.client as mqtt

log = Log("i12")
BASE = "http://127.0.0.1:8090"
TOKEN = None


def api(method, path, body=None):
    req = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", **({"X-Authorization": "Bearer " + TOKEN} if TOKEN else {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        t = r.read().decode()
        return json.loads(t) if t else None


def cond(op, v):
    return {"key": {"type": "TIME_SERIES", "key": "temperature_c"}, "valueType": "NUMERIC",
            "predicate": {"type": "NUMERIC", "operation": op, "value": {"defaultValue": v}}}


def profile(name, clear_below, duration_s=None):
    spec = {"type": "SIMPLE"} if not duration_s else {"type": "DURATION", "unit": "SECONDS", "predicate": {"defaultValue": duration_s}}
    alarm = {"id": "hi", "alarmType": "Sim_HighTemp", "propagate": False,
             "createRules": {"MAJOR": {"condition": {"condition": [cond("GREATER", 80.0)], "spec": spec}}},
             "clearRule": {"condition": {"condition": [cond("LESS" if clear_below < 80 else "LESS_OR_EQUAL", float(clear_below))], "spec": {"type": "SIMPLE"}}}}
    body = {"name": name, "type": "DEFAULT", "transportType": "DEFAULT", "provisionType": "DISABLED",
            "profileData": {"configuration": {"type": "DEFAULT"}, "transportConfiguration": {"type": "DEFAULT"},
                            "provisionConfiguration": {"type": "DISABLED"}, "alarms": [alarm]}}
    ex = api("GET", "/api/deviceProfiles?pageSize=100&page=0&textSearch=" + urllib.parse.quote(name))["data"]
    if ex:
        body["id"] = ex[0]["id"]; body["version"] = ex[0].get("version")
    return api("POST", "/api/deviceProfile", body)


def ensure_device_profile_node():
    """ThingsBoard 4.4.2: Root Rule Chain mặc định KHÔNG có nút Device Profile (TbDeviceProfileNode), nên luật cảnh báo
    trong device profile không chạy (lần chạy 10/12 01:45: 0 cảnh báo ở cả 3 profile). Gắn nút này vào ĐẦU root chain:
    nó giữ trạng thái cảnh báo theo từng thiết bị và tạo / giải trừ cảnh báo, rồi chuyển tiếp tin nhắn như cũ."""
    root = next(r for r in api("GET", "/api/ruleChains?pageSize=100&page=0")["data"] if r["root"])
    md = api("GET", f"/api/ruleChain/{root['id']['id']}/metadata")
    if any(n["type"].endswith("TbDeviceProfileNode") for n in md["nodes"]):
        return "đã có"
    first = md["firstNodeIndex"]
    md["nodes"].append({"type": "org.thingsboard.rule.engine.profile.TbDeviceProfileNode", "name": "Device Profile Node",
                        "debugSettings": None, "singletonMode": False, "queueName": None, "configurationVersion": 0,
                        "configuration": {"persistAlarmRulesState": False, "fetchAlarmRulesStateOnStart": False},
                        "additionalInfo": {"layoutX": 120, "layoutY": 150}})
    new = len(md["nodes"]) - 1
    md["connections"].append({"fromIndex": new, "toIndex": first, "type": "Success"})
    md["firstNodeIndex"] = new
    api("POST", "/api/ruleChain/metadata", md)
    return "đã gắn"


def series(seed=2212):
    rng = random.Random(seed)
    out = []
    for t in range(330):
        if t < 120: v = 80 + rng.uniform(-1.5, 1.5)
        elif t < 130: v = 86.0
        elif t < 200: v = 77 + rng.uniform(-0.5, 0.5)
        elif t < 300: v = 81 + 7 * (t - 200) / 100
        else: v = 70.0
        out.append((t, round(v, 2), not (240 <= t < 260)))
    return out


def main():
    global TOKEN
    TOKEN = api("POST", "/api/auth/login", {"username": "tenant@thingsboard.org", "password": "tenant"})["token"]
    log("root rule chain: Device Profile node", ensure_device_profile_node())
    time.sleep(3)
    profs = {"P1": profile("Sim_P1_mot_nguong", 80), "P2": profile("Sim_P2_hai_nguong", 75), "P3": profile("Sim_P3_hai_nguong_tre30", 75, 30)}
    log("device profile OK", {k: v["id"]["id"] for k, v in profs.items()})
    devs = {}
    for k, p in profs.items():
        name = f"Sim_Temp_{k}"
        try:
            d = api("GET", f"/api/tenant/devices?deviceName={name}")
        except Exception:
            d = api("POST", "/api/device", {"name": name, "type": p["name"], "deviceProfileId": p["id"]})
        tok = api("GET", f"/api/device/{d['id']['id']}/credentials")["credentialsId"]
        devs[k] = {"id": d["id"]["id"], "token": tok}
    data = series()
    clients = {}
    for k, d in devs.items():
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"lab-i12-{k}")
        c.username_pw_set(d["token"]); c.connect("127.0.0.1", 1884, 30); c.loop_start(); clients[k] = c
    # thêm 24/12 (sau khi quay video): lượt trước bị ngắt giữa chừng thì P1 / P2 còn cảnh báo mở, lượt này sẽ đếm thiếu. Gửi 70 °C để giải trừ hết trước khi tính giờ.
    for c in clients.values():
        c.publish("v1/devices/me/telemetry", json.dumps({"ts": int(time.time() * 1000), "values": {"temperature_c": 70.0}}), qos=1).wait_for_publish(10)
    time.sleep(3)
    con_mo = [k for k, d in devs.items() if api("GET", f"/api/alarm/DEVICE/{d['id']}?pageSize=10&page=0&searchStatus=ACTIVE")["data"]]
    if con_mo:
        sys.exit(f"Còn cảnh báo đang mở ở {con_mo} dù đã gửi 70 °C; giải trừ trên ThingsBoard rồi chạy lại.")
    t0 = time.time(); t0ms = int(t0 * 1000); acked = None; first_over_200 = None
    for t, v, send in data:
        while time.time() < t0 + t:
            time.sleep(0.01)
        ts = int(time.time() * 1000)
        if send:
            for c in clients.values():
                c.publish("v1/devices/me/telemetry", json.dumps({"ts": ts, "values": {"temperature_c": v}}), qos=1)
        if t >= 200 and v > 80 and first_over_200 is None and send:
            first_over_200 = ts
        if t == 280 and acked is None:          # M5: ack cảnh báo đang mở của P2
            al = api("GET", f"/api/alarm/DEVICE/{devs['P2']['id']}?pageSize=10&page=0&searchStatus=ACTIVE")["data"]
            if al:
                api("POST", f"/api/alarm/{al[0]['id']['id']}/ack")
                acked = {"id": al[0]["id"]["id"], "ack_ts": int(time.time() * 1000)}
                time.sleep(1)
                acked["trang_thai_sau_ack"] = api("GET", f"/api/alarm/{acked['id']}")["status"]
            log("ack P2", acked)
    time.sleep(10)
    for c in clients.values():
        c.loop_stop(); c.disconnect()

    res = {}
    for k, d in devs.items():
        al = api("GET", f"/api/alarm/DEVICE/{d['id']}?pageSize=200&page=0&sortProperty=createdTime&sortOrder=ASC")["data"]
        al = [a for a in al if a["type"] == "Sim_HighTemp" and a["createdTime"] >= t0ms]
        rel = lambda x: round((x - t0ms) / 1000, 1) if x else None
        items = [{"tao_s": rel(a["createdTime"]), "giai_tru_s": rel(a.get("clearTs") or a.get("endTs") if a.get("cleared") or a["status"].startswith("CLEARED") else None),
                  "status": a["status"]} for a in al]
        res[k] = {"so_lan_tao": len(items), "tao_0_120s": sum(1 for x in items if x["tao_s"] < 120),
                  "gai_120_130s": any(120 <= x["tao_s"] < 140 for x in items),
                  "canh_bao_dau_doan_tang_s": next((x["tao_s"] for x in items if x["tao_s"] >= 200), None), "chi_tiet": items}
    vuot = rel(first_over_200) if first_over_200 else None
    for k in res:
        a = res[k]["canh_bao_dau_doan_tang_s"]
        res[k]["tre_so_voi_vuot_dau_s"] = round(a - vuot, 1) if a is not None and vuot is not None else None
    if acked:
        acked["trang_thai_cuoi"] = api("GET", f"/api/alarm/{acked['id']}")["status"]
    log("KQ", json.dumps(res, ensure_ascii=False))
    log.luu({"thingsboard": "4.4.2 (127.0.0.1:8090), alarm rules trong device profile + nút Device Profile gắn đầu Root Rule Chain (4.4 mặc định không có)", "nguong": {"tao": 80, "giai_tru_P2_P3": 75, "tre_P3_s": 30},
             "day": "330 s, 1 mẫu/s, seed 2212; 240–260 s không gửi", "vuot_80_dau_doan_tang_s": vuot, "profile": res, "M5_ack_P2": acked})


if __name__ == "__main__":
    main()
