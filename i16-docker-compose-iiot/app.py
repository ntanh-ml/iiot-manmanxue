"""i16 lab: bridge (đọc Modbus giả 1 s -> MQTT) và consumer (MQTT -> InfluxDB). Dữ liệu giả, mạng nội bộ Docker.
Cả hai TỰ NỐI LẠI khi mất kết nối: paho reconnect_delay_set + vòng thử lại Modbus / InfluxDB.
Mỗi 5 s in một dòng đếm (STAT ...) để demo.py đọc từ `docker logs`."""
import json, math, os, queue, sys, threading, time, urllib.error, urllib.request
import paho.mqtt.client as mqtt

TOPIC = "demo/linea/sim_plc_01/telemetry"


def mq(cid, nhan=None):
    """nhan: hàm nhận tin (chỉ consumer). Gắn TRƯỚC khi nối, vì broker gửi ngay các tin còn giữ cho phiên cũ."""
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid, clean_session=False, manual_ack=nhan is not None)
    c.on_message = nhan
    c.reconnect_delay_set(1, 5)
    st = {"noi": 0, "mat": 0}
    c.on_connect = lambda cl, *a: (nhan and cl.subscribe(TOPIC, qos=1), st.__setitem__("noi", st["noi"] + 1), print(f"MQTT_CONNECT {int(time.time()*1000)}", flush=True))
    c.on_disconnect = lambda *a: (st.__setitem__("mat", st["mat"] + 1), print(f"MQTT_DISCONNECT {int(time.time()*1000)}", flush=True))
    while True:
        try:
            c.connect("mosquitto", 1883, 10); break
        except Exception as e:
            print("MQTT_RETRY", e, flush=True); time.sleep(2)
    c.loop_start()
    return c, st


def bridge():
    from pymodbus.client import ModbusTcpClient
    c, st = mq("i16-bridge")
    m = ModbusTcpClient("plc", port=5020, timeout=2)
    gui = loi = 0; t_stat = time.time()
    while True:
        t = time.time()
        try:
            if not m.connected:
                m.connect()
            r = m.read_holding_registers(0, count=1, device_id=1)
            if r.isError():
                raise RuntimeError(str(r))
            raw = r.registers[0]; v = (raw - 65536 if raw > 32767 else raw) / 10   # 16 bit có dấu, giống "16int" của gateway
            info = c.publish(TOPIC, json.dumps({"ts": int(t * 1000), "temperature_c": v}), qos=1)
            gui += 1 if info.rc in (mqtt.MQTT_ERR_SUCCESS, mqtt.MQTT_ERR_NO_CONN) else 0   # NO_CONN với QoS 1: tin đã xếp hàng trong RAM, nối lại sẽ gửi
        except Exception as e:
            loi += 1; m.close()
        if time.time() - t_stat >= 5:
            print(f"STAT bridge {int(time.time()*1000)} gui={gui} loi_modbus={loi} mqtt_noi={st['noi']} mqtt_mat={st['mat']}", flush=True); t_stat = time.time()
        time.sleep(max(0, 1 - (time.time() - t)))


def consumer():
    tok = os.environ["INFLUX_TOKEN"]
    url = "http://influxdb:8086/api/v2/write?org=lab&bucket=iiot&precision=ms"
    # Chỉ báo ACK cho broker SAU khi InfluxDB ghi xong: kho hỏng hay consumer bị tắt thì broker vẫn giữ tin (Mosquitto mặc định
    # giữ tối đa 1.000 tin chờ mỗi phiên, 1 tin/s là khoảng 17 phút; lâu hơn thì tin mới bị bỏ). Tin gửi lại có cùng ts nên InfluxDB ghi đè, không trùng.
    dem = {"nhan": 0, "ghi": 0, "loi_ghi": 0, "tin_hong": 0}   # loi_ghi = số lần thử hỏng; tin_hong = tin bị bỏ hẳn vì nội dung sai
    cho = queue.Queue()
    def on_msg(cl, u, msg):   # ghi ở luồng khác để luồng MQTT vẫn giữ nhịp với broker khi kho hỏng
        dem["nhan"] += 1; cho.put(msg)
    def ghi(tin):
        """Trả về khi đã ghi xong; ValueError nếu tin sai nội dung. Kho hỏng thì thử lại mãi."""
        p = json.loads(tin); v, ts = float(p["temperature_c"]), int(p["ts"])
        if not math.isfinite(v): raise ValueError("temperature_c không phải số đo")
        line = f"temperature,device=Sim_PLC_01 temperature_c={v} {ts}".encode()
        while True:
            try:
                rq = urllib.request.Request(url, data=line, method="POST", headers={"Authorization": f"Token {tok}"})
                urllib.request.urlopen(rq, timeout=3).read(); return
            except Exception as e:
                if isinstance(e, urllib.error.HTTPError) and e.code in (400, 413, 422): raise ValueError(f"InfluxDB từ chối: {e}")
                dem["loi_ghi"] += 1; time.sleep(1)
    def chay_ghi():
        while True:
            msg = cho.get()
            try: ghi(msg.payload); dem["ghi"] += 1
            except Exception as e: dem["tin_hong"] += 1; print("TIN_HONG", repr(e)[:120], flush=True)
            c.ack(msg.mid, msg.qos)
    c, st = mq("i16-consumer", on_msg)
    threading.Thread(target=chay_ghi, daemon=True).start()
    while True:
        time.sleep(5)
        print(f"STAT consumer {int(time.time()*1000)} nhan={dem['nhan']} ghi={dem['ghi']} loi_ghi={dem['loi_ghi']} tin_hong={dem['tin_hong']} cho={cho.qsize()} mqtt_noi={st['noi']} mqtt_mat={st['mat']}", flush=True)


if __name__ == "__main__":
    {"bridge": bridge, "consumer": consumer}[sys.argv[1]]()
