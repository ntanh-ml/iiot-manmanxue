"""Nguồn giả 50 điểm cho i05 (tiến trình riêng). Dùng: nguon.py <modbus|opcua|mqtt> <yen|don> <file ghi sự kiện>. Chờ dòng 'go' ở stdin."""
import asyncio, json, logging, random, sys, time
logging.disable(logging.CRITICAL)
CONG = {"modbus": 5051, "opcua": 4851, "mqtt": 1893}


def kich_ban(ten):
    """Danh sách (giây, điểm, giá trị). Điểm 0–48: giá trị là số thứ tự thay đổi. Điểm 49: xung 100 ms (1 rồi về 0). Seed cố định -> mọi giao thức nhận CÙNG chuỗi."""
    r, sk, seq = random.Random(5), [], [0] * 50
    if ten == "yen":      # 60 s: mỗi giây 1 điểm đổi; 10 xung
        for s in range(60):
            p = r.randrange(49); seq[p] += 1; sk.append((s + r.random() * 0.9, p, seq[p]))
        for i in range(10):
            t = 3 + i * 5.5 + r.random() * 0.9; sk += [(t, 49, 1), (t + 0.1, 49, 0)]
    else:                 # 20 s: cả 49 điểm đổi mỗi 100 ms
        for k in range(200):
            for p in range(49): seq[p] += 1; sk.append((k * 0.1, p, seq[p]))
    return sorted(sk)


async def main(loai, kb, fn):
    gt = [0] * 50
    if loai == "modbus":
        from pymodbus.server import ModbusTcpServer
        from pymodbus.simulator import DataType, SimData, SimDevice
        async def hd(fc, start, addr, count, regs, values): regs[:50] = gt
        s = ModbusTcpServer(SimDevice(id=1, simdata=[SimData(address=0, values=[0] * 50, datatype=DataType.REGISTERS)], action=hd), address=("127.0.0.1", CONG[loai]))
        asyncio.create_task(s.serve_forever())
        async def dat(p, v): pass
    elif loai == "opcua":
        from asyncua import Server, ua
        s = Server(); await s.init(); s.set_endpoint(f"opc.tcp://127.0.0.1:{CONG[loai]}/demo/"); s.set_security_policy([ua.SecurityPolicyType.NoSecurity])
        o = await s.nodes.objects.add_object(ua.NodeId("LineA", 2), ua.QualifiedName("LineA", 2))
        ns = [await o.add_variable(ua.NodeId(f"Tag{p:02d}", 2), ua.QualifiedName(f"Tag{p:02d}", 2), 0, ua.VariantType.UInt16) for p in range(50)]
        await s.start()
        async def dat(p, v): await ns[p].write_value(ua.DataValue(ua.Variant(v, ua.VariantType.UInt16)))
    else:
        import paho.mqtt.client as mqtt
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="nguon_i05", protocol=mqtt.MQTTv5)
        c.max_inflight_messages_set(100); c.connect("127.0.0.1", 1896); c.loop_start()   # 1896 = proxy đếm byte đoạn nguồn -> broker
        async def dat(p, v): c.publish(f"demo/line-a/tag{p:02d}/telemetry", json.dumps({"v": v}), 1)
    await asyncio.sleep(1); print("san sang", flush=True)
    await asyncio.to_thread(sys.stdin.readline)
    t0, ghi = time.perf_counter(), []
    for t, p, v in kich_ban(kb):
        d = t0 + t - time.perf_counter()
        if d > 0: await asyncio.sleep(d)
        gt[p] = v; ghi.append((time.perf_counter(), p, v)); await dat(p, v)
    open(fn, "w").write("\n".join(f"{t:.6f},{p},{v}" for t, p, v in ghi))
    await asyncio.sleep(3); print("xong", flush=True); await asyncio.to_thread(sys.stdin.readline)

if __name__ == "__main__": asyncio.run(main(*sys.argv[1:4]))
