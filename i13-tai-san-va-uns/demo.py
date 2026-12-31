"""i13 Tài sản và UNS. Thiết kế (viết TRƯỚC khi chạy, 10/12/2026). Dữ liệu giả, tên giả, chỉ 127.0.0.1.
Lab: ThingsBoard CE 4.4.2 riêng (tb/docker-compose.yml, web 127.0.0.1:8090, MQTT 127.0.0.1:1884), cài kèm dữ liệu mẫu
(tài khoản tenant mặc định của bản cài thử). Mọi thực thể của demo có tiền tố Sim_ để không lẫn dữ liệu mẫu.

Dựng: tài sản Sim_DemoPlant (Plant) -> Sim_LineA, Sim_LineB (Line) bằng quan hệ Contains; 12 thiết bị bơm giả Sim_Pump_A01..A06,
Sim_Pump_B01..B06 (type pump), 6 thiết bị mỗi dây chuyền, quan hệ Contains Line -> thiết bị. Nhãn hiển thị (label): A01 và B01 cùng
là 「一號泵」 (cố ý trùng). Mỗi thiết bị gửi 5 mẫu qua MQTT (token riêng) với khóa có đơn vị trong tên: pressure_bar, temperature_c;
giá trị mỗi thiết bị KHÁC nhau theo công thức cố định (để phát hiện lẫn dữ liệu): pressure = 2 + i/10, temperature = 40 + i.
Chủ đề UNS (chỉ là bảng ánh xạ, kiểm 1–1): demo/<line>/<device_id>/telemetry.

Phép đo, thứ tự cố định:
 M1 Số thiết bị: danh sách nguồn (12) vs số thiết bị Sim_Pump_ trên nền tảng; tên nào thiếu / thừa.
 M2 Lọc theo dây chuyền: thiết bị con của Sim_LineA / Sim_LineB qua quan hệ (API relations) và qua truy vấn thực thể theo quan hệ
    (cách một dashboard dùng "entity alias"): mỗi bên 6, không có thiết bị của dây chuyền kia.
 M3 Hai thiết bị cùng nhãn 「一號泵」: đọc giá trị mới nhất theo ID của từng cái → đúng giá trị mỗi cái đã gửi (không lẫn).
 M4 Mỗi thiết bị: có đủ 2 khóa, giá trị mới nhất khớp mẫu cuối đã gửi, có thời điểm cập nhật cuối.
 M5 Bảng ánh xạ UNS: 12 chủ đề khác nhau, mỗi ID đúng 1 chủ đề.
Kết quả thế nào ghi thế ấy.
"""
import json, os, sys, time, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from chung import Log
import paho.mqtt.client as mqtt

log = Log("i13")
BASE = "http://127.0.0.1:8090"
TOKEN = None


def api(method, path, body=None):
    req = urllib.request.Request(BASE + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", **({"X-Authorization": "Bearer " + TOKEN} if TOKEN else {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        t = r.read().decode()
        return json.loads(t) if t else None


def login(user="tenant@thingsboard.org", pw="tenant"):
    global TOKEN
    TOKEN = None
    TOKEN = api("POST", "/api/auth/login", {"username": user, "password": pw})["token"]


def find_or_create(kind, name, typ, label=None):
    try:
        e = api("GET", f"/api/tenant/{kind}s?{kind}Name={urllib.parse.quote(name)}")
        if e and e.get("id"):
            return e
    except Exception:
        pass
    body = {"name": name, "type": typ}
    if label:
        body["label"] = label
    return api("POST", f"/api/{kind}", body)


def relate(frm, to):
    api("POST", "/api/relation", {"from": frm["id"], "to": to["id"], "type": "Contains", "typeGroup": "COMMON"})


def main():

    login()
    log("đăng nhập tenant OK")
    plant = find_or_create("asset", "Sim_DemoPlant", "Plant")
    lines = {k: find_or_create("asset", f"Sim_Line{k}", "Line") for k in "AB"}
    for ln in lines.values():
        relate(plant, ln)
    src = []          # danh sách nguồn: (device_name, line, label, i)
    i = 0
    for k in "AB":
        for n in range(1, 7):
            i += 1
            src.append((f"Sim_Pump_{k}{n:02d}", k, "一號泵" if n == 1 else f"{n}號泵", i))
    devs = {}
    for name, k, label, idx in src:
        d = find_or_create("device", name, "pump", label)
        relate(lines[k], d)
        cred = api("GET", f"/api/device/{d['id']['id']}/credentials")
        devs[name] = {"id": d["id"]["id"], "token": cred["credentialsId"], "line": k, "label": label, "i": idx}
    log("dựng xong: 1 nhà máy, 2 dây chuyền, 12 thiết bị")

    # gửi 5 mẫu / thiết bị
    sent_last = {}; t_dau = int(time.time() * 1000)
    for name, d in devs.items():
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"lab-{name}")
        c.username_pw_set(d["token"])
        c.connect("127.0.0.1", 1884, 30)
        c.loop_start()
        for s in range(5):
            ts = int(time.time() * 1000)
            vals = {"pressure_bar": round(2 + d["i"] / 10 + s * 0.01, 3), "temperature_c": round(40 + d["i"] + s * 0.1, 2)}
            c.publish("v1/devices/me/telemetry", json.dumps({"ts": ts, "values": vals}), qos=1).wait_for_publish(10)
            sent_last[name] = (ts, vals)
            time.sleep(0.05)
        c.loop_stop(); c.disconnect()
    log("đã gửi 60 mẫu")
    time.sleep(3)

    # M1
    lst = api("GET", "/api/tenant/devices?pageSize=100&page=0&textSearch=Sim_Pump_")["data"]
    plat = sorted(x["name"] for x in lst if x["name"].startswith("Sim_Pump_"))
    srcn = sorted(n for n, *_ in src)
    m1 = {"nguon": len(srcn), "nen_tang": len(plat), "thieu": sorted(set(srcn) - set(plat)), "thua": sorted(set(plat) - set(srcn))}
    log("M1", m1)
    # M2
    m2 = {}
    for k, ln in lines.items():
        rel = api("GET", f"/api/relations/info?fromId={ln['id']['id']}&fromType=ASSET")
        names = sorted(r["toName"] for r in rel if r["to"]["entityType"] == "DEVICE")
        q = {"entityFilter": {"type": "relationsQuery", "rootEntity": {"entityType": "ASSET", "id": ln["id"]["id"]},
                              "direction": "FROM", "maxLevel": 1, "filters": [{"relationType": "Contains", "entityTypes": ["DEVICE"]}]},
             "pageLink": {"page": 0, "pageSize": 50}, "entityFields": [{"type": "ENTITY_FIELD", "key": "name"}]}
        res = api("POST", "/api/entitiesQuery/find", q)["data"]
        qn = sorted(e["latest"]["ENTITY_FIELD"]["name"]["value"] for e in res)
        m2[k] = {"quan_he": len(names), "truy_van": len(qn), "lan_day_khac": [n for n in names + qn if not n.startswith(f"Sim_Pump_{k}")]}
    log("M2", m2)
    # M3 + M4
    m4, ok_all, du_mau = {}, True, True
    for name, d in devs.items():
        v = api("GET", f"/api/plugins/telemetry/DEVICE/{d['id']}/values/timeseries?keys=pressure_bar,temperature_c")
        got = {k: float(v[k][0]["value"]) for k in ("pressure_bar", "temperature_c") if k in v}
        ts_last = max(int(v[k][0]["ts"]) for k in v) if v else None
        exp = sent_last[name][1]
        ok = got == exp and ts_last == sent_last[name][0]
        ok_all &= ok
        # thêm 24/12 (sau khi quay video): đếm đủ 5 mẫu, vì chỉ so mẫu cuối thì mất mẫu giữa không lộ
        h = api("GET", f"/api/plugins/telemetry/DEVICE/{d['id']}/values/timeseries?keys=pressure_bar,temperature_c&startTs={t_dau}&endTs={sent_last[name][0] + 1}&limit=1000&orderBy=ASC")
        so_mau = {k: len(h.get(k, [])) for k in ("pressure_bar", "temperature_c")}; du_mau &= set(so_mau.values()) == {5}
        m4[name] = {"du_khoa": len(got) == 2, "khop": ok, "ts_cuoi": ts_last, "so_mau_nhan": so_mau}
    same = [n for n, d in devs.items() if d["label"] == "一號泵"]
    m3 = {"nhan": "一號泵", "thiet_bi": same, "gia_tri": {n: m4[n]["khop"] for n in same},
          "ap_suat": {n: sent_last[n][1]["pressure_bar"] for n in same}}
    log("M3", m3); log("M4 mẫu cuối khớp:", ok_all, "| đủ 5 mẫu mỗi khóa:", du_mau)
    # M5
    topics = {n: f"demo/line{d['line'].lower()}/{n.lower()}/telemetry" for n, d in devs.items()}
    m5 = {"so_chu_de": len(set(topics.values())), "so_id": len(topics), "vi_du": topics["Sim_Pump_A01"]}
    log("M5", m5)
    log.luu({"thingsboard": "4.4.2 (CE, cài thử có dữ liệu mẫu, 127.0.0.1:8090)", "M1_so_thiet_bi": m1, "M2_loc_day_chuyen": m2,
             "M3_trung_nhan": m3, "M4_moi_thiet_bi": {"tat_ca_khop": ok_all, "du_5_mau": du_mau, "chi_tiet": m4}, "M5_uns": m5})


if __name__ == "__main__":
    main()
