"""i05 Hỏi định kỳ hay đẩy. Thiết kế (viết TRƯỚC khi chạy, 9/12/2026). Chỉ loopback, dữ liệu giả, cùng một chuỗi sự kiện (seed cố định, nguon.py).
Kịch bản "yen" 60 s (mỗi giây 1 trong 49 điểm đổi + 10 xung 100 ms ở điểm thứ 50) và "don" 20 s (49 điểm đổi mỗi 100 ms = 9800 thay đổi).
5 cấu hình: modbus_1s, modbus_200ms (1 yêu cầu đọc gộp 50 thanh ghi); opcua_q1, opcua_q10 (một Subscription, publishing 200 ms, hàng đợi 1 hoặc 10 mỗi biến); mqtt_qos1 (nguồn phát ngay khi đổi, mỗi thay đổi 1 tin JSON).
Nguồn và bên nhận là hai tiến trình trên cùng máy, cùng đồng hồ QPC. Byte = nội dung TCP hai chiều (không gồm tiêu đề IP / TCP) ở đoạn sát bên nhận, sau khi đã kết nối; MQTT ghi thêm đoạn nguồn -> broker.
Trễ = lúc nguồn đổi giá trị -> lúc chương trình nhận thấy giá trị đó lần đầu. Sót = giá trị không bao giờ thấy. Trùng = nhận lại đúng giá trị vừa nhận (với Modbus: đọc lại giá trị không đổi là bình thường, không tính).
Giới hạn: mạng loopback, broker trong Docker, thư viện Python; không phải số của PLC thật.
"""
import asyncio, json, logging, os, subprocess, sys, tempfile, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from chung import Log, phan_vi
from proxy import Proxy
logging.disable(logging.CRITICAL)
log = Log("i05")


def nhan_modbus(nhan, dung, san, ck):
    from pymodbus.client import ModbusTcpClient
    c = ModbusTcpClient("127.0.0.1", port=5052); c.connect(); cu = [0] * 50; c.read_holding_registers(0, count=50, device_id=1)
    san.set(); moc = time.perf_counter(); k = 0
    while not dung.is_set():
        r = c.read_holding_registers(0, count=50, device_id=1).registers; t = time.perf_counter(); k += 1
        for p in range(50):
            if r[p] != cu[p]: nhan.append((t, p, r[p])); cu[p] = r[p]
        time.sleep(max(0, moc + k * ck - time.perf_counter()))
    c.close()


def nhan_opcua(nhan, dung, san, q):
    async def chay():
        from asyncua import Client, ua
        async with Client("opc.tcp://127.0.0.1:4852/demo/") as c:
            class H:
                def datachange_notification(self, node, val, data): nhan.append((time.perf_counter(), int(node.nodeid.Identifier[3:]), val))
            s = await c.create_subscription(200, H())
            kq = await s.subscribe_data_change([c.get_node(ua.NodeId(f"Tag{p:02d}", 2)) for p in range(50)], queuesize=q)
            await asyncio.sleep(1); nhan.clear(); san.set()
            while not dung.is_set(): await asyncio.sleep(0.1)
    asyncio.run(chay())


def nhan_mqtt(nhan, dung, san, _):
    import paho.mqtt.client as mqtt
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="nhan_i05", protocol=mqtt.MQTTv5)
    c.on_message = lambda c, u, m: nhan.append((time.perf_counter(), int(m.topic.split("/")[2][3:]), json.loads(m.payload)["v"]))
    c.on_connect = lambda c, *a: c.subscribe("demo/line-a/+/telemetry", 1); c.on_subscribe = lambda *a: san.set()
    c.connect("127.0.0.1", 1895); c.loop_start(); dung.wait(); c.disconnect(); c.loop_stop()


CH = {"modbus_1s": ("modbus", nhan_modbus, 1.0), "modbus_200ms": ("modbus", nhan_modbus, 0.2), "opcua_q1": ("opcua", nhan_opcua, 1), "opcua_q10": ("opcua", nhan_opcua, 10), "mqtt_qos1": ("mqtt", nhan_mqtt, None)}
KQ = {}; tm = tempfile.mkdtemp(prefix="i05_")
px = {"modbus": Proxy(5052, ("127.0.0.1", 5051)), "opcua": Proxy(4852, ("127.0.0.1", 4851)), "mqtt": Proxy(1895, ("127.0.0.1", 1893))}; pn = Proxy(1896, ("127.0.0.1", 1893))
for kb in ("yen", "don"):
    for ten, (loai, ham, ts) in CH.items():
        fn = os.path.join(tm, f"{kb}_{ten}.csv"); ng = subprocess.Popen([sys.executable, os.path.join(HERE, "nguon.py"), loai, kb, fn], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        assert ng.stdout.readline().strip() == "san sang"
        nhan, dung, san = [], threading.Event(), threading.Event()
        th = threading.Thread(target=ham, args=(nhan, dung, san, ts)); th.start(); assert san.wait(15), ten
        time.sleep(1.5); P = px[loai]; P.len = P.xuong = pn.len = pn.xuong = 0
        t0 = time.perf_counter(); ng.stdin.write("go\n"); ng.stdin.flush(); ng.stdout.readline(); T = time.perf_counter() - t0
        b = dict(byte_gui=P.len, byte_nhan=P.xuong); bn = (pn.len + pn.xuong) if loai == "mqtt" else None
        dung.set(); ng.stdin.write("x\n"); ng.stdin.flush(); th.join(20); ng.wait(20)
        sk = [(float(a), int(p), int(v)) for a, p, v in (l.split(",") for l in open(fn))]
        dau, trung, cuoi = {}, 0, {}
        for t, p, v in nhan:
            if p == 49: continue
            if cuoi.get(p) == v: trung += 1
            cuoi[p] = v; dau.setdefault((p, v), t)
        doi = [x for x in sk if x[1] != 49]; tre = [(dau[p, v] - t) * 1000 for t, p, v in doi if (p, v) in dau]
        xung = sum(1 for _, p, v in sk if p == 49 and v == 1); thay = sum(1 for _, p, v in nhan if p == 49 and v == 1)
        r = dict(giay_do=round(T, 1), thay_doi=len(doi), nhan_duoc=len(tre), sot=len(doi) - len(tre), trung=trung, tre_ms_p50=round(phan_vi(tre, .5), 1), tre_ms_p95=round(phan_vi(tre, .95), 1), tre_ms_max=round(max(tre), 1), **b, byte_hai_chieu=sum(b.values()), byte_moi_giay=round(sum(b.values()) / T), byte_nguon_toi_broker=bn, xung=xung, xung_thay=thay)
        KQ.setdefault(kb, {})[ten] = r; log(kb, ten, r); time.sleep(1)
log.luu(KQ | {"ghi_chu": "byte = nội dung TCP hai chiều đoạn sát bên nhận, không gồm tiêu đề IP/TCP và bước kết nối"}); os._exit(0)
