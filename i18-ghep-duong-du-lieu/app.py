"""i18 lab (10/12/2026): plc giả + bridge + consumer. Dữ liệu giả, mạng nội bộ Docker.
plc      : Modbus TCP 5020, HR0 = nhiệt độ x10, HR1 = số thứ tự (tăng 1 mỗi giây, quay vòng 65536). Đổi mỗi 1 s.
bridge   : đọc HR0..HR1 mỗi 1 s -> MQTT demo/linea/sim_plc_i18/telemetry {ts (đồng hồ "thiết bị" + lệch), temperature_c, plc_seq, msg_seq}.
           Lệnh qua MQTT demo/ctl (JSON): {"skew_s": lệch giờ nguồn} và {"rate_hz": số tin mỗi giây, mặc định 1}.
consumer : nhận -> gắn cờ chất lượng (|ts nguồn - giờ nhận| > 5 s -> "time_suspect", ngược lại "ok") -> ghi InfluxDB từng điểm.
           Mỗi giây in STAT: msg_seq cuối đã ghi, số đã ghi, trễ (giờ ghi - ts nguồn) p50 / max trong giây đó.
"""
import asyncio, json, math, os, random, statistics, sys, threading, time, urllib.request

TOPIC = "demo/linea/sim_plc_i18/telemetry"
DUNG_SAI_S = 5.0


def plc():
    from pymodbus.server import ModbusTcpServer
    from pymodbus.simulator import DataType, SimData, SimDevice
    st = {"raw": 8500, "seq": 0}
    async def hd(fc, start, addr, count, regs, values):
        regs[0] = st["raw"]; regs[1] = st["seq"]
    async def chay():
        s = ModbusTcpServer(SimDevice(id=1, simdata=[SimData(address=0, values=[0, 0], datatype=DataType.REGISTERS)], action=hd), address=("0.0.0.0", 5020))
        asyncio.create_task(s.serve_forever())
        r = random.Random(1818); k = 0
        while True:
            st["raw"] = int(round((850.0 + 3.0 * math.sin(2 * math.pi * k / 120) + r.gauss(0, 0.3)) * 10)); st["seq"] = k % 65536; k += 1
            await asyncio.sleep(1 - time.time() % 1)
    asyncio.run(chay())


def mq(cid, on_connect=None):
    import paho.mqtt.client as mqtt
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid, clean_session=False)
    c.reconnect_delay_set(1, 5)
    def oc(cl, *a):
        print(f"MQTT_CONNECT {int(time.time()*1000)}", flush=True)
        if on_connect: on_connect(cl)
    c.on_connect = oc
    while True:
        try:
            c.connect("mosquitto", 1883, 10); break
        except Exception as e:
            print("MQTT_RETRY", e, flush=True); time.sleep(2)
    return c


def bridge():
    from pymodbus.client import ModbusTcpClient
    ctl = {"skew_s": 0.0, "rate_hz": 1}
    def on_msg(cl, u, m):
        ctl.update(json.loads(m.payload)); print(f"CTL {int(time.time()*1000)} {json.dumps(ctl)}", flush=True)
    c = mq("i18-bridge", on_connect=lambda cl: cl.subscribe("demo/ctl", qos=1)); c.on_message = on_msg; c.loop_start()
    m = ModbusTcpClient("plc", port=5020, timeout=2)
    msg_seq = 0; t_stat = time.time()
    while True:
        t = time.time()
        try:
            if not m.connected: m.connect()
            r = m.read_holding_registers(0, count=2, device_id=1)
            if r.isError(): raise RuntimeError(str(r))
            v, pseq = r.registers[0] / 10, r.registers[1]
            n = max(1, int(ctl["rate_hz"]))
            for i in range(n):
                msg_seq += 1
                ts = int((time.time() + ctl["skew_s"]) * 1000)
                c.publish(TOPIC, json.dumps({"ts": ts, "temperature_c": v, "plc_seq": pseq, "msg_seq": msg_seq}), qos=1)
                if n > 1: time.sleep(max(0, (t + (i + 1) / n) - time.time()))
        except Exception as e:
            print("LOI", e, flush=True); m.close()
        if time.time() - t_stat >= 1:
            print(f"STAT bridge {int(time.time()*1000)} msg_seq={msg_seq}", flush=True); t_stat = time.time()
        time.sleep(max(0, 1 - (time.time() - t)))


def consumer():
    tok = os.environ["INFLUX_TOKEN"]
    url = "http://influxdb:8086/api/v2/write?org=lab&bucket=iiot&precision=ms"
    dem = {"ghi": 0, "loi_ghi": 0, "cuoi": 0, "tre": []}; khoa = threading.Lock()
    def on_msg(cl, u, msg):
        t_nhan = time.time() * 1000
        p = json.loads(msg.payload)
        q = "ok" if abs(p["ts"] - t_nhan) <= DUNG_SAI_S * 1000 else "time_suspect"
        line = (f"temperature,device=Sim_PLC_i18,quality={q} temperature_c={p['temperature_c']},plc_seq={p['plc_seq']}i,"
                f"msg_seq={p['msg_seq']}i,recv_ms={int(t_nhan)}i {p['ts']}").encode()
        for _ in range(5):
            try:
                rq = urllib.request.Request(url, data=line, method="POST", headers={"Authorization": f"Token {tok}"})
                urllib.request.urlopen(rq, timeout=3).read(); break
            except Exception as e:
                loi = e; time.sleep(0.5)
        else:   # 5 lần đều hỏng: tin này MẤT ở chặng ghi (broker vẫn nhận ACK), phải đếm riêng, không tính là đã ghi
            with khoa: dem["loi_ghi"] += 1
            print(f"MAT_KHI_GHI msg_seq={p['msg_seq']} {loi!r}", flush=True); return
        t_ghi = time.time() * 1000
        with khoa:
            dem["ghi"] += 1; dem["cuoi"] = p["msg_seq"]; dem["tre"].append(t_ghi - (p["ts"] if q == "ok" else t_nhan))
    c = mq("i18-consumer", on_connect=lambda cl: cl.subscribe(TOPIC, qos=1)); c.on_message = on_msg; c.loop_start()
    while True:
        time.sleep(1 - time.time() % 1)
        with khoa:
            tr = dem["tre"]; dem["tre"] = []
            print(f"STAT consumer {int(time.time()*1000)} ghi={dem['ghi']} loi_ghi={dem['loi_ghi']} msg_seq_cuoi={dem['cuoi']} "
                  f"tre_p50={round(statistics.median(tr)) if tr else -1} tre_max={round(max(tr)) if tr else -1} n={len(tr)}", flush=True)


if __name__ == "__main__":
    {"plc": plc, "bridge": bridge, "consumer": consumer}[sys.argv[1]]()
