"""i04 MQTT 5.0. Thiết kế (viết TRƯỚC khi chạy, 9/12/2026). Mosquitto 2.0.23 trong Docker (127.0.0.1:1893), paho-mqtt, dữ liệu giả.
A. Một bên phát, hai bên nhận cùng đăng ký một chủ đề: phát 10 tin, đếm mỗi bên.
B. Bên nhận tới SAU: phát 5 tin thường rồi mới đăng ký -> nhận mấy tin; phát 5 tin có cờ retain rồi mới đăng ký -> nhận mấy tin, tin nào, cờ retain.
C. QoS khi có lỗi mạng (proxy loopback cắt kết nối đúng một lần ở tin thứ 5 / 10 tin, bên phát tự nối lại, phiên giữ 300 s):
   lỗi 1 "gói PUBLISH mất trước khi tới broker" với QoS 0, 1, 2; lỗi 2 "broker nhận rồi nhưng gói trả lời (PUBACK / PUBREC) mất" với QoS 1, 2.
   Bên nhận nối thẳng broker, QoS 2. Đếm số tin nhận, số tin khác nhau, số trùng. Mỗi ca 5 lần. Không kỳ vọng trước.
D. Will (keep alive 10 s, will delay 0, QoS 1), mỗi ca 5 lần, đo từ lúc gây lỗi tới lúc bên nhận thấy "offline":
   d1 giết tiến trình phát; d2 mạng im lặng (kết nối còn mở nhưng không gói nào qua); d3 ngắt bình thường (DISCONNECT) -> chờ 20 s, đếm số Will.
"""
import json, os, subprocess, sys, threading, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import paho.mqtt.client as mqtt
from paho.mqtt.packettypes import PacketTypes
from paho.mqtt.properties import Properties
CONG, CP = 1893, 1894
GOC = "demo/line-a/sim-furnace-01/"


def phien(giay):
    p = Properties(PacketTypes.CONNECT); p.SessionExpiryInterval = giay; return p


def khach(ten, cong=CONG, on=None, sub=None, qos=2, keep=60, giu=0, will=None, sach=True):
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=ten, protocol=mqtt.MQTTv5)
    c.reconnect_delay_set(1, 1); xong = threading.Event()
    if will: c.will_set(*will)
    c.on_message = on
    c.on_subscribe = lambda *a: xong.set()
    c.on_connect = lambda cl, *a: cl.subscribe(sub, qos) if sub else xong.set()
    c.connect("127.0.0.1", cong, keepalive=keep, clean_start=sach, properties=phien(giu))
    c.loop_start(); assert xong.wait(5), ten
    return c


def phat(c, chu, v, qos=1, retain=False, cho=True):
    i = c.publish(chu, json.dumps({"seq": v, "temperature_c": 850 + v / 10}), qos, retain)
    if cho: i.wait_for_publish(15)
    return i


def het(*cs):
    for c in cs: c.disconnect(); c.loop_stop()


def main():
    from chung import Log, phan_vi
    from proxy import Proxy
    log = Log("i04"); kq = {"broker": "eclipse-mosquitto:2.0.23", "paho_mqtt": mqtt.__version__ if hasattr(mqtt, "__version__") else "2.2.0", "keep_alive_s": 10}
    t = GOC + "telemetry"
    # A
    n1, n2 = [], []
    a = khach("bang", on=lambda c, u, m: n1.append(json.loads(m.payload)["seq"]), sub=t)
    b = khach("ghi", on=lambda c, u, m: n2.append(json.loads(m.payload)["seq"]), sub=t)
    p = khach("phat")
    for i in range(10): phat(p, t, i)
    time.sleep(0.5); het(a, b); kq["A"] = dict(phat=10, bang_nhan=n1, ghi_nhan=n2); log("A", kq["A"])
    # B
    n = []; on = lambda c, u, m: n.append(dict(seq=json.loads(m.payload)["seq"], retain=bool(m.retain)))
    a = khach("toi_sau_1", on=on, sub=t); time.sleep(1); het(a); kq["B"] = {"tin_thuong_da_phat": 10, "toi_sau_nhan": list(n)}
    for i in range(20, 25): phat(p, t, i, retain=True)
    n.clear(); a = khach("toi_sau_2", on=on, sub=t); time.sleep(1); kq["B"]["retain_da_phat"] = 5; kq["B"]["toi_sau_nhan_retain"] = list(n)
    phat(p, t, 25, retain=True); time.sleep(0.5); kq["B"]["sau_do_tin_moi_toi_ben_dang_nghe"] = n[-1]; het(a)
    p.publish(t, b"", 1, True).wait_for_publish(); log("B", kq["B"]); het(p)
    # C
    kq["C"] = []
    for loi, qos in [("publish_mat", 0), ("publish_mat", 1), ("publish_mat", 2), ("tra_loi_mat", 1), ("tra_loi_mat", 2)]:
        for lan in range(5):
            chu = f"{GOC}qos/{loi}{qos}{lan}"; n = []; px = Proxy(CP, ("127.0.0.1", CONG))
            s = khach("nhan_c", on=lambda c, u, m: n.append(json.loads(m.payload)["seq"]), sub=chu)
            c = khach(f"phat_c{loi}{qos}{lan}", cong=CP, giu=300, sach=False)
            for i in range(10):
                if i == 4:
                    if loi == "publish_mat": px.cat_len = 3
                    else: px.cat_xuong = 4 if qos == 1 else 5
                phat(c, chu, i, qos, cho=qos > 0)
                if i == 4:
                    h = time.time()   # QoS 0 không chờ xác nhận: đợi bên phát nối lại rồi phát tiếp, để chỉ khác đúng một lần lỗi
                    while (px.da_cat == 0 or not c.is_connected()) and time.time() - h < 15: time.sleep(0.05)
                time.sleep(0.15)
            time.sleep(1.5); het(c, s); px.dong(); time.sleep(0.2)
            r = dict(loi=loi, qos=qos, lan=lan + 1, da_cat=px.da_cat, nhan=len(n), khac_nhau=len(set(n)), mat=10 - len(set(n)), trung=len(n) - len(set(n))); kq["C"].append(r); log("C", r, n)
    # D
    st = GOC + "status"; kq["D"] = {}
    def phat_con(cong): return subprocess.Popen([sys.executable, os.path.abspath(__file__), "phat", str(cong)], stdout=subprocess.PIPE, stdin=subprocess.PIPE, text=True)
    for ca in ("d1_giet_tien_trinh", "d2_mang_im_lang", "d3_ngat_binh_thuong"):
        tre = []; dem = 0
        for lan in range(5):
            px = Proxy(CP, ("127.0.0.1", CONG)); ev = threading.Event(); moc = {}
            def on(c, u, m):
                if m.payload == b"offline": moc["t"] = time.perf_counter(); ev.set()
            s = khach("nhan_d", on=on, sub=st); q = phat_con(CP); q.stdout.readline(); time.sleep(2 + lan * 0.7)
            t0 = time.perf_counter()
            if ca[1] == "1": q.kill()
            elif ca[1] == "2": px.cam = True
            else: q.stdin.write("x\n"); q.stdin.flush()
            if ev.wait(20 if ca[1] == "3" else 40): dem += 1; tre.append(round(moc["t"] - t0, 3))
            q.kill(); q.wait(); het(s); px.dong(); time.sleep(0.3)
        kq["D"][ca] = dict(so_lan=5, thay_offline=dem, tre_s=tre, trung_vi_s=phan_vi(tre, .5)); log(ca, kq["D"][ca])
    log.luu(kq)


if __name__ == "__main__":
    if len(sys.argv) > 1:   # bên phát chạy tiến trình riêng để có thể giết thật
        c = khach("phat_will", cong=int(sys.argv[2]), keep=10, will=(GOC + "status", "offline", 1, False))
        c.publish(GOC + "status", "online", 1); print("ok", flush=True); sys.stdin.readline(); het(c); time.sleep(30)
    else: main()
