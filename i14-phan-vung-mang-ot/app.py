"""i14: ba vai trong lab. plc = PLC giả (Modbus, tự chạy vòng điều khiển); relay = điểm trung gian duy nhất ở cả hai mạng, chỉ ĐỌC PLC rồi cho xem bằng HTTP GET; bang = bảng giám sát ở mạng văn phòng."""
import asyncio, json, socket, sys, threading, time, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

def plc():
    from pymodbus.server import ModbusTcpServer
    from pymodbus.simulator import DataType, SimData, SimDevice
    st = {"T": 8500, "k": 0}
    async def hd(fc, start, addr, count, regs, values): regs[0], regs[1] = st["T"], st["k"] % 65536
    async def chay():
        s = ModbusTcpServer(SimDevice(id=1, simdata=[SimData(address=0, values=[0, 0], datatype=DataType.REGISTERS)], action=hd), address=("0.0.0.0", 5020))
        asyncio.create_task(s.serve_forever()); nong = True
        while True:
            nong = True if st["T"] < 8450 else False if st["T"] > 8550 else nong
            st["T"] += 2 if nong else -2; st["k"] += 1
            if st["k"] % 10 == 0: print(json.dumps({"t": time.time(), "chu_ky": st["k"], "nhiet": st["T"] / 10}))
            await asyncio.sleep(0.1)
    asyncio.run(chay())

def relay():
    from pymodbus.client import ModbusTcpClient
    moi = {}
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            cu = time.time() - moi.get("gateway_time", 0) > 5   # chưa đọc được PLC, hoặc lần đọc cuối quá 5 s: báo 503, không đưa số cũ như số mới
            b = json.dumps({"loi": "stale", "gateway_time": moi.get("gateway_time")} if cu else moi).encode()
            self.send_response(404 if self.path != "/telemetry" else 503 if cu else 200); self.end_headers(); self.wfile.write(b if self.path == "/telemetry" else b"")
        def log_message(self, *a): pass
    threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", 8000), H).serve_forever, daemon=True).start()
    c = ModbusTcpClient("plc", port=5020)
    while True:
        try:
            if not c.connected: c.connect()
            r = c.read_holding_registers(0, count=2, device_id=1); moi.update(device_id="Sim_PLC_01", temperature_c=r.registers[0] / 10, chu_ky=r.registers[1], gateway_time=time.time())
        except Exception as e: print("relay:", e); c.close()
        time.sleep(1)

def thu(ip):
    """Chạy trong container bang: đúng hai kết nối cố định. 1) qua relay; 2) thẳng tới PLC (theo tên, và theo địa chỉ IP)."""
    kq = {}
    try: kq["qua_relay"] = {"duoc": True, "du_lieu": json.load(urllib.request.urlopen("http://relay:8000/telemetry", timeout=5))}
    except Exception as e: kq["qua_relay"] = {"duoc": False, "loi": str(e)}
    for ten, dc in (("thang_PLC_theo_ten", "plc"), ("thang_PLC_theo_IP", ip)):
        t = time.time()
        try: socket.create_connection((dc, 5020), 5).close(); kq[ten] = {"duoc": True}
        except Exception as e: kq[ten] = {"duoc": False, "loi": f"{type(e).__name__}: {e}"}
        kq[ten]["giay"] = round(time.time() - t, 2)
    print(json.dumps(kq))

{"plc": plc, "relay": relay, "bang": lambda: time.sleep(1e6), "thu": lambda: thu(sys.argv[2])}[sys.argv[1]]()
