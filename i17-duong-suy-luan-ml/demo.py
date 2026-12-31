"""i17 Đường suy luận: mô hình khoảng dự đoán của ML EP28 (v29, CQR) chạy trực tuyến, kết quả lên ThingsBoard. Dữ liệu giả, tên giả.
Thiết kế (viết TRƯỚC khi chạy, 10/12/2026):
- Mô hình: KHÔNG huấn luyện lại. Lấy nguyên tham số v29 đã xuất (`v29.json`: mu_train, sd_train,
  w/b điểm OLS, w/b QR 5% / 95%, q_cqr). Đầu vào 4 cảm biến tại phút t (進料量, 一次空氣流量, 爐溫, 含氧量 — đúng thứ tự NAMES),
  chuẩn hóa bằng mu/sd của tập huấn luyện; đầu ra: điểm dự đoán + khoảng CQR 90% cho 蒸汽流量 trung bình 60 phút tới.
- Dữ liệu: bộ giả lập EP03 lấy nguyên văn từ `ep03_build_notebook.py` (như v29), seed 2951 (= đoạn kiểm tra v29).
- M0 dựng lại đúng không: tính offline CQR trên cả đoạn kiểm tra (43,140 phút) và so tỉ lệ phủ với số v29 đã chấm (test.methods.CQR.cov).
  Đây là kiểm việc dựng lại; không phải chấm mô hình lần nữa.
- Phát lại trực tuyến: 240 phút đầu của đoạn kiểm tra, tăng tốc 1 phút giả = 0,25 s thật. Nguồn giả phát 4 tin MQTT riêng (mỗi cảm biến
  một chủ đề, kèm ts đo = mốc giả lập) tới Mosquitto riêng (127.0.0.1:1898). Chương trình suy luận nhận, xếp theo ts đo, ghép đủ 4 cảm biến
  của cùng phút; hạn chót = khi đã thấy tin của phút t+2 (= 2 phút giả). Thiếu / quá hạn -> đánh dấu, KHÔNG dự đoán.
  Tình huống cài sẵn: phút 60–64 không gửi 含氧量 (thiếu); phút 120 gửi 爐溫 trễ 3 phút giả (đến sau hạn chót); phút 180 gửi 進料量
  trễ 1 phút giả (vẫn trước hạn chót -> phải ghép đúng).
- Kết quả gửi ThingsBoard (MQTT 127.0.0.1:1884) vào thiết bị RIÊNG Sim_Model_EP28 (pred, lo, hi, status, model_version, target "next_60min_mean"),
  giá trị đo thật (蒸汽流量 tức thời) vào Sim_Furnace_EP28 — hai ô tách biệt.
- Đo: M1 online = offline (sai khác lớn nhất pred / lo / hi trên các phút đủ dữ liệu); M2 số phút bị đánh dấu thiếu / quá hạn, tin trễ
  được xử lý thế nào; M3 độ trễ từng chặng (nguồn phát -> chương trình nhận; tính toán; gửi -> ThingsBoard lưu, đo bằng REST trên 20 mẫu);
  M4 lúc kết thúc: bao nhiêu dự đoán đã có "đáp án" (đủ 60 phút sau), bao nhiêu còn chờ -> chưa tính sai số. Không nêu điểm số mô hình.
Kết quả thế nào ghi thế ấy.
"""
import json, os, re, subprocess, sys, threading, time, urllib.request
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from chung import Log
import paho.mqtt.client as mqtt

log = Log("i17")
V29 = json.load(open(os.path.join(HERE, "v29.json"), encoding="utf-8"))  # = ml-manmanxue/v29-khoang-du-doan/data/v29.json
TB = "http://127.0.0.1:8090"; TOKEN = None
MODEL_VERSION = "v29-CQR-2026-11-23"
TEN = ["feed_tph", "primary_air_nm3h", "furnace_temp_c", "o2_pct"]   # thứ tự = NAMES của bộ giả lập
H = 60; N_PHAT = 240; NHIP = 0.25; CHO_NGUON_S = 3.0; LECH_GIO_MS = 5000


def sim(seed=2951, days=31):
    s = open(os.path.join(HERE, "ep03_build_notebook.py"), encoding="utf-8").read()  # = bộ giả lập EP03 của ml-manmanxue
    B = [c.strip() for c in re.findall(r'code\(r"""(.*?)"""\)', s, re.S)]
    dong = B[0][B[0].index("def lag"):].split("\n"); lag = [dong[0]]
    for d in dong[1:]:
        if d.strip() and not d.startswith((" ", "\t")): break
        lag.append(d)
    lag_src = "\n".join(lag) + "\n"
    core = B[1].split("hours = t_min / 60")[0].replace("default_rng(2026)", f"default_rng({seed})").replace("DAYS = 14", f"DAYS = {days}")
    ns = {"np": np}; exec(lag_src, ns); exec(core, ns)
    return ns["raw"][1440:], ns["steam"][1440:], ns["NAMES"]


def tham_so():
    def tim(k):
        for sec in V29.values():
            if isinstance(sec, dict) and k in sec: return sec[k]
        raise KeyError(k)
    return {"mu": np.array(tim("mu_train")), "sd": np.array(tim("sd_train")),
            "w": np.array(V29["point_model"]["w_ols_std"]), "b": V29["point_model"]["b_ols_std"],
            "w05": np.array(V29["qr_model"]["w_q05_std"]), "b05": V29["qr_model"]["b_q05_std"],
            "w95": np.array(V29["qr_model"]["w_q95_std"]), "b95": V29["qr_model"]["b_q95_std"], "q": V29["calibration"]["q_cqr"]}


def du_doan(T, x):
    z = (np.asarray(x, float) - T["mu"]) / T["sd"]
    return float(T["b"] + z @ T["w"]), float(T["b05"] + z @ T["w05"] - T["q"]), float(T["b95"] + z @ T["w95"] + T["q"])


def tb(method, path, body=None):
    rq = urllib.request.Request(TB + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                headers={"Content-Type": "application/json", **({"X-Authorization": "Bearer " + TOKEN} if TOKEN else {})})
    with urllib.request.urlopen(rq, timeout=15) as r:
        t = r.read(); return json.loads(t) if t else None


def thiet_bi(ten):
    try:
        d = tb("GET", f"/api/tenant/devices?deviceName={ten}")
    except Exception:
        d = tb("POST", "/api/device", {"name": ten, "type": "default"})
    return d["id"]["id"], tb("GET", f"/api/device/{d['id']['id']}/credentials")["credentialsId"]


def main():
    global TOKEN
    T = tham_so()
    raw, steam, names = sim()
    log("NAMES", list(names))
    # M0
    N = len(steam); cs = np.cumsum(np.r_[0.0, steam]); rows = np.arange(N - H); y = (cs[rows + 1 + H] - cs[rows + 1]) / H
    Z = (raw[rows] - T["mu"]) / T["sd"]
    lo = T["b05"] + Z @ T["w05"] - T["q"]; hi = T["b95"] + Z @ T["w95"] + T["q"]
    cov = float(((y >= lo) & (y <= hi)).mean())
    m0 = {"so_phut": int(len(rows)), "ti_le_phu_dung_lai": round(cov, 5), "ti_le_phu_v29": round(V29["test"]["methods"]["CQR"]["cov"], 5),
          "lech": round(abs(cov - V29["test"]["methods"]["CQR"]["cov"]), 6)}
    log("M0", m0)

    # broker riêng cho demo
    subprocess.run(["docker", "rm", "-f", "iiot_i17_mqtt"], capture_output=True)
    subprocess.run(["docker", "run", "-d", "--name", "iiot_i17_mqtt", "-p", "127.0.0.1:1898:1883", "eclipse-mosquitto:2.0.23",
                    "mosquitto", "-c", "/mosquitto-no-auth.conf"], capture_output=True, check=True)
    time.sleep(2)
    TOKEN = tb("POST", "/api/auth/login", {"username": "tenant@thingsboard.org", "password": "tenant"})["token"]
    id_m, tok_m = thiet_bi("Sim_Model_EP28"); id_f, tok_f = thiet_bi("Sim_Furnace_EP28")
    tb("POST", f"/api/plugins/telemetry/DEVICE/{id_m}/attributes/SERVER_SCOPE", {"model_version": MODEL_VERSION, "target": "steam_tph_next_60min_mean",
                                                                                 "interval": "CQR 90%", "label": "模擬資料，非實廠數據"})
    tbm = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="i17-model"); tbm.username_pw_set(tok_m); tbm.connect("127.0.0.1", 1884); tbm.loop_start()
    tbf = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="i17-furnace"); tbf.username_pw_set(tok_f); tbf.connect("127.0.0.1", 1884); tbf.loop_start()

    anchor = (int(time.time() * 1000) // 60000) * 60000 - (N_PHAT + 5) * 60000
    buf = {}; ket = {}; tre_nhan = []; tre_tinh = []; gui_tb = {}; khoa = threading.Lock()
    toi_da = {"phut": -1, "tiep": 0, "luc": None}; ghi = {"thieu": [], "qua_han": [], "tin_tre_sau_han": [], "tin_tre_kip": [], "nguon_dung": [], "gio_tuong_lai": []}

    def xu_ly_toi(han):
        # đi qua MỌI phút, không chỉ các phút có trong buf: phút mất cả 4 cảm biến cũng phải được đánh dấu
        for p in range(toi_da["tiep"], han + 1):
            toi_da["tiep"] = p + 1
            d = buf.get(p, {})
            if len(d) < 4:
                ghi["thieu"].append(p)
                st = "資料不全"
                tbm.publish("v1/devices/me/telemetry", json.dumps({"ts": anchor + p * 60000, "values": {"status": st, "model_version": MODEL_VERSION}}), qos=1)
                ket[p] = None; continue
            t1 = time.perf_counter(); pr = du_doan(T, [d[k] for k in TEN]); tre_tinh.append((time.perf_counter() - t1) * 1000)
            ket[p] = pr
            gui_tb[p] = int(time.time() * 1000)
            tbm.publish("v1/devices/me/telemetry", json.dumps({"ts": anchor + p * 60000, "values": {"pred_tph": round(pr[0], 3), "lo_tph": round(pr[1], 3),
                        "hi_tph": round(pr[2], 3), "status": "OK", "model_version": MODEL_VERSION}}), qos=1)

    het_phat = threading.Event()
    def canh_nguon():
        # không có phút MỚI nào thì không gì đẩy hạn chót: tự báo sau CHO_NGUON_S giây thật, để bảng không giữ mãi chữ "OK" cũ
        # (tính cả lúc nguồn im từ đầu, và lúc nguồn vẫn gửi nhưng cứ lặp lại giờ đo cũ)
        while not het_phat.wait(0.2):
            with khoa:
                if toi_da["luc"] is None or time.time() - toi_da["luc"] < CHO_NGUON_S: continue
                toi_da["luc"] = None; xu_ly_toi(toi_da["phut"])
                ghi["nguon_dung"].append(int(toi_da["phut"]) + 1)
                tbm.publish("v1/devices/me/telemetry", json.dumps({"ts": anchor + (toi_da["phut"] + 1) * 60000,
                            "values": {"status": "來源中斷", "model_version": MODEL_VERSION}}), qos=1)

    def on_msg(c, u, m):
        t_nhan = time.time() * 1000; p = json.loads(m.payload); k = m.topic.rsplit("/", 1)[1]
        phut = (p["ts"] - anchor) // 60000
        with khoa:
            tre_nhan.append(t_nhan - p["sent_ms"])
            if p["ts"] > t_nhan + LECH_GIO_MS:
                # giờ đo nằm ở tương lai = đồng hồ nguồn sai. Nhận vào thì hạn chót nhảy vọt, mọi dữ liệu đúng tới sau đều bị coi là trễ
                ghi["gio_tuong_lai"].append({"phut": int(phut), "cam_bien": k}); return
            if phut < toi_da["tiep"]:
                ghi["tin_tre_sau_han"].append({"phut": int(phut), "cam_bien": k}); return
            if p.get("tre"): ghi["tin_tre_kip"].append({"phut": int(phut), "cam_bien": k})
            buf.setdefault(phut, {}).setdefault(k, p["v"])   # giữ giá trị tới trước: tin lặp cùng giờ đo không được ghi đè
            if phut > toi_da["phut"]:
                toi_da["phut"] = phut; toi_da["luc"] = time.time(); xu_ly_toi(phut - 2)

    sub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="i17-infer"); sub.on_message = on_msg
    sub.on_connect = lambda c, *a: c.subscribe("demo/sim_furnace/+", qos=1)   # đăng ký lại sau mỗi lần nối lại; chỉ gọi một lần thì đứt mạng xong là im luôn
    sub.connect("127.0.0.1", 1898); sub.loop_start()
    pub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="i17-source"); pub.connect("127.0.0.1", 1898); pub.loop_start()
    time.sleep(1)
    toi_da["luc"] = time.time(); threading.Thread(target=canh_nguon, daemon=True).start()
    tre_lai = []   # (phut_gui_luc, phut_goc, cam_bien)
    t0 = time.time()
    for i in range(N_PHAT + 3):
        while time.time() < t0 + i * NHIP: time.sleep(0.002)
        for (pg, ph, k) in [x for x in tre_lai if x[0] == i]:
            j = TEN.index(k)
            pub.publish(f"demo/sim_furnace/{k}", json.dumps({"ts": anchor + ph * 60000, "v": float(raw[ph, j]), "sent_ms": time.time() * 1000, "tre": True}), qos=1)
        if i >= N_PHAT: continue
        for j, k in enumerate(TEN):
            if k == "o2_pct" and 60 <= i <= 64: continue
            if k == "furnace_temp_c" and i == 120: tre_lai.append((123, i, k)); continue
            if k == "feed_tph" and i == 180: tre_lai.append((181, i, k)); continue
            pub.publish(f"demo/sim_furnace/{k}", json.dumps({"ts": anchor + i * 60000, "v": float(raw[i, j]), "sent_ms": time.time() * 1000}), qos=1)
        tbf.publish("v1/devices/me/telemetry", json.dumps({"ts": anchor + i * 60000, "values": {"steam_tph": round(float(steam[i]), 3)}}), qos=1)
    het_phat.set(); time.sleep(2)   # tắt canh nguồn trước khi đợi xả hết, để lúc kết thúc bình thường không bị báo là nguồn dừng
    with khoa:
        xu_ly_toi(N_PHAT - 1)

    # M3: ThingsBoard lưu sau bao lâu (20 mẫu cuối, đo lại bằng gửi mới có ts riêng, đọc REST)
    tre_tb = []
    for s in range(20):
        ts = anchor + (N_PHAT + 1) * 60000 + s * 1000; t_gui = time.time()
        tbm.publish("v1/devices/me/telemetry", json.dumps({"ts": ts, "values": {"latency_probe": s}}), qos=1)
        while time.time() - t_gui < 10:
            v = tb("GET", f"/api/plugins/telemetry/DEVICE/{id_m}/values/timeseries?keys=latency_probe")
            if v.get("latency_probe") and int(v["latency_probe"][0]["ts"]) == ts:
                tre_tb.append((time.time() - t_gui) * 1000); break
            time.sleep(0.02)
    for c in (sub, pub, tbm, tbf): c.loop_stop(); c.disconnect()
    subprocess.run(["docker", "rm", "-f", "iiot_i17_mqtt"], capture_output=True)

    # M1
    lech = []
    for p, pr in ket.items():
        if pr is None: continue
        off = du_doan(T, raw[p])   # offline: cùng hàm, đầu vào đọc thẳng từ mảng giả lập
        lech.append(max(abs(a - b) for a, b in zip(pr, off)))
    pct = lambda a, q: round(float(np.percentile(a, q)), 2) if len(a) else None
    res = {"M0_dung_lai_mo_hinh": m0,
           "M1_online_offline": {"phut_du_doan": len(lech), "lech_lon_nhat": float(max(lech)) if lech else None},
           "M2_thieu_tre": {"phut_danh_dau_thieu": sorted(int(x) for x in ghi["thieu"]), "tin_tre_sau_han_bi_bo": ghi["tin_tre_sau_han"],
                            "tin_tre_kip_ghep_dung": ghi["tin_tre_kip"], "nguon_dung_tu_phut": ghi["nguon_dung"], "tin_gio_tuong_lai_bi_bo": ghi["gio_tuong_lai"], "phut_180_co_du_doan": ket.get(180) is not None,
                            "phut_180_khop_offline": (ket.get(180) is not None and max(abs(a - b) for a, b in zip(ket[180], du_doan(T, raw[180]))) < 1e-9)},
           "M3_do_tre_ms": {"nguon_toi_chuong_trinh_p50": pct(tre_nhan, 50), "p95": pct(tre_nhan, 95),
                            "tinh_toan_p50": pct(tre_tinh, 50), "tinh_toan_p95": pct(tre_tinh, 95),
                            "gui_toi_thingsboard_luu_p50": pct(tre_tb, 50), "p95_tb": pct(tre_tb, 95), "so_mau_tb": len(tre_tb)},
           "M4_dap_an": {"du_doan": len(lech), "da_du_60_phut_sau": sum(1 for p, pr in ket.items() if pr is not None and p + H < N_PHAT),
                         "con_cho": sum(1 for p, pr in ket.items() if pr is not None and p + H >= N_PHAT)}}
    log("KQ", json.dumps(res, ensure_ascii=False))
    log.luu({"mo_hinh": f"{MODEL_VERSION}: tham số từ v29.json (không huấn luyện lại)",
             "du_lieu": f"bộ giả lập EP03 seed 2951 (đoạn kiểm tra v29); phát lại {N_PHAT} phút, 1 phút giả = {NHIP} s",
             "thingsboard": "4.4.2, thiết bị Sim_Model_EP28 (dự đoán) tách khỏi Sim_Furnace_EP28 (đo)", **res})


if __name__ == "__main__":
    main()
