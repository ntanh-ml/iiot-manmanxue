"""i01 OT và IT. Thiết kế (viết TRƯỚC khi chạy, 9/12/2026):
Ba tiến trình Windows riêng, chỉ loopback, dữ liệu giả:
  plc      : "PLC giả lập": mỗi 100 ms tính nhiệt độ lò giả, bật / tắt gia nhiệt theo ngưỡng (bật < 845, tắt > 855 °C), đổi °C -> số thô 4–20 mA (0–1200 °C -> 0–16000) rồi đổi ngược ra °C, đưa vào thanh ghi Modbus 127.0.0.1:5031.
  gateway  : mỗi 1 s đọc thanh ghi, ghi SQLite (có giờ đọc).
  bang     : mỗi 1 s đọc mẫu mới nhất trong SQLite, ghi file trạng thái (giá trị, giờ mẫu, giờ hiển thị).
Kịch bản 90 s: 0–30 đủ; 30–50 DỪNG HẲN tiến trình bảng; 50–65 đủ; 65–85 DỪNG HẲN gateway; 85–90 bật lại gateway.
Đo: số chu kỳ PLC và nhiệt độ nhỏ nhất / lớn nhất mỗi đoạn; số mẫu lưu mỗi đoạn; bảng thấy mẫu cũ bao nhiêu giây khi gateway dừng; dấu vết một mẫu qua 5 khâu.
Giới hạn: "PLC" là chương trình Python; kết quả chỉ nói kiến trúc NÀY (bảng chỉ đọc, điều khiển nằm ở tiến trình PLC).
"""
import asyncio, json, os, sqlite3, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
CONG = 5031


def plc(tm):
    from pymodbus.server import ModbusTcpServer
    from pymodbus.simulator import DataType, SimData, SimDevice
    rong = {"tho": 0, "c10": 0}

    async def chay():
        async def hanh_dong(fc, start, addr, count, regs, values):  # trả giá trị hiện tại mỗi lần được hỏi
            regs[0], regs[1] = rong["tho"], rong["c10"]
        dev = SimDevice(id=1, simdata=[SimData(address=0, values=[0, 0], datatype=DataType.REGISTERS)], action=hanh_dong)
        srv = ModbusTcpServer(dev, address=("127.0.0.1", CONG))
        asyncio.create_task(srv.serve_forever())
        T, nong, k = 850.0, True, 0
        f = open(os.path.join(tm, "plc.csv"), "w", buffering=1)
        t0 = time.time()
        while True:
            nong = True if T < 845 else False if T > 855 else nong
            T += 0.15 if nong else -0.15
            rong["tho"] = round(T / 1200 * 16000)          # 4–20 mA -> số thô
            rong["c10"] = round(rong["tho"] / 16000 * 12000)  # PLC đổi lại ra 0,1 °C
            f.write(f"{time.time():.3f},{T:.2f},{int(nong)},{rong['tho']},{rong['c10']}\n")
            k += 1
            await asyncio.sleep(max(0, t0 + k * 0.1 - time.time()))
    asyncio.run(chay())


def gateway(tm):
    from pymodbus.client import ModbusTcpClient
    c = ModbusTcpClient("127.0.0.1", port=CONG); c.connect()
    db = sqlite3.connect(os.path.join(tm, "kho.db")); db.execute("pragma journal_mode=wal")
    db.execute("create table if not exists m(t real, tho int, c real)")
    while True:
        r = c.read_holding_registers(0, count=2, device_id=1)
        db.execute("insert into m values(?,?,?)", (time.time(), r.registers[0], r.registers[1] / 10)); db.commit()
        time.sleep(1 - time.time() % 1)


def bang(tm):
    f = open(os.path.join(tm, "bang.csv"), "a", buffering=1)
    while True:
        db = sqlite3.connect(os.path.join(tm, "kho.db"))
        r = db.execute("select t,c from m order by t desc limit 1").fetchone(); db.close()
        n = time.time()
        if r: f.write(f"{n:.3f},{r[0]:.3f},{r[1]}\n")
        time.sleep(1)


def main():
    from chung import Log
    log = Log("i01"); tm = tempfile.mkdtemp(prefix="i01_")
    bat = lambda ten: subprocess.Popen([sys.executable, os.path.abspath(__file__), ten, tm])
    p = {"plc": bat("plc")}; time.sleep(2)
    p["gateway"] = bat("gateway"); time.sleep(2); p["bang"] = bat("bang"); time.sleep(2)
    t0 = time.time(); moc = {}
    def toi(s): time.sleep(max(0, t0 + s - time.time()))
    def dung(x): p[x].kill(); p[x].wait(); log("dừng hẳn", x)
    moc["du_1"] = [t0, t0 + 30]; toi(30)
    dung("bang"); a = time.time(); toi(50); moc["bang_tat"] = [a, time.time()]
    p["bang"] = bat("bang"); log("bật lại bảng"); a = time.time(); toi(65); moc["du_2"] = [a, time.time()]
    dung("gateway"); a = time.time(); toi(85); moc["gateway_tat"] = [a, time.time()]
    p["gateway"] = bat("gateway"); log("bật lại gateway"); toi(90)
    for x in p.values(): x.kill(); x.wait()
    doc = lambda fn: [[float(v) for v in l.split(",")] for l in open(os.path.join(tm, fn)) if l.endswith("\n")]
    P, B = doc("plc.csv"), doc("bang.csv")
    db = sqlite3.connect(os.path.join(tm, "kho.db")); M = db.execute("select * from m order by t").fetchall(); db.close()
    kq = {"doan": {}}
    for ten, (a, b) in moc.items():
        pp = [x for x in P if a <= x[0] < b]; bb = [x for x in B if a <= x[0] < b]
        dt = [y[0] - x[0] for x, y in zip(pp, pp[1:])]
        kq["doan"][ten] = dict(giay=round(b - a, 1), chu_ky_plc=len(pp), chu_ky_plc_moi_giay=round(len(pp) / (b - a), 2), khoang_cach_lon_nhat_ms=round(max(dt) * 1000),
            nhiet_thap=min(x[1] for x in pp), nhiet_cao=max(x[1] for x in pp), doi_gia_nhiet=sum(x[2] != y[2] for x, y in zip(pp, pp[1:])),
            mau_luu=sum(a <= x[0] < b for x in M), bang_cap_nhat=len(bb), mau_cu_nhat_bang_thay_s=round(max([x[0] - x[1] for x in bb], default=0), 2) if bb else None)
        log(ten, kq["doan"][ten])
    m = next(x for x in M if x[0] > t0 + 10)
    pl = max((x for x in P if x[0] <= m[0]), key=lambda x: x[0]); b = next(x for x in B if abs(x[1] - m[0]) < 0.002)
    kq["mot_mau"] = {"1_cam_bien_c": pl[1], "2_plc_so_tho": int(pl[3]), "2_plc_c": pl[4] / 10, "3_gateway_doc_sau_plc_ms": round((m[0] - pl[0]) * 1000), "4_luu_c": m[2], "5_bang_hien_sau_gateway_ms": round((b[0] - m[0]) * 1000), "5_bang_c": b[2]}
    log("một mẫu", kq["mot_mau"]); log.luu(kq)


if __name__ == "__main__":
    {"plc": plc, "gateway": gateway, "bang": bang}[sys.argv[1]](sys.argv[2]) if len(sys.argv) > 1 else main()
