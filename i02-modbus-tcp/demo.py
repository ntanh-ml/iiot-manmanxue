"""i02 Modbus TCP. Thiết kế (viết trước khi chạy). server.py chạy ở tiến trình riêng, client ở đây, loopback (KHÔNG đại diện mạng nhà máy).
1. Gửi một yêu cầu FC03 (offset 0, 1 thanh ghi) bằng socket trần, in byte hai chiều, tách MBAP; đối chiếu bằng PyModbus client (phải cùng 265).
2. Độ trễ hỏi–đáp, client PyModbus, 1 thanh ghi: chu kỳ 1000 ms × 30, 200 ms × 150, 50 ms × 600 (mỗi mức 30 s, khác cả số mẫu). Báo p50 / p95 / lớn nhất. Lần đọc đầu (làm nóng) bỏ.
3. 20 thanh ghi liền nhau: 20 yêu cầu × 1 so với 1 yêu cầu × 20, lặp 100 lần; đếm byte Modbus (MBAP + PDU, không gồm TCP/IP) và thời gian.
4. Cổng nghe nhưng không bao giờ trả lời: timeout 0,5 s phải ra "逾時", không ra 0.
5. Đọc offset 9000 (không có): máy chủ trả mã ngoại lệ.
"""
import os, socket, struct, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from chung import Log, phan_vi
import pymodbus
from pymodbus.client import ModbusTcpClient
from pymodbus.exceptions import ModbusException

log = Log("i02")
H, P = "127.0.0.1", 5020
sv = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(__file__), "server.py")])
kq = {"pymodbus": pymodbus.__version__, "dia_chi": f"{H}:{P} (loopback)"}
try:
    for _ in range(50):
        try:
            socket.create_connection((H, P), 0.3).close(); break
        except OSError:
            time.sleep(0.2)
    # 1
    req = struct.pack(">HHHBBHH", 0x0001, 0, 6, 1, 3, 0, 1)
    with socket.create_connection((H, P), 2) as s:
        s.settimeout(2)
        s.sendall(req); res = s.recv(260)
    tid, pid, ln, uid, fc, bc = struct.unpack(">HHHBBB", res[:9])
    gt = struct.unpack(">H", res[9:11])[0]
    kq["khung"] = dict(yeu_cau=req.hex(" "), phan_hoi=res.hex(" "), mbap=dict(transaction_id=tid, protocol_id=pid, length=ln, unit_id=uid), function_code=fc, byte_count=bc, gia_tri=gt, do_dai_yeu_cau=len(req), do_dai_phan_hoi=len(res))
    log("yêu cầu ", req.hex(" ")); log("phản hồi", res.hex(" ")); log(kq["khung"]["mbap"], "giá trị", gt)
    assert (tid, pid, uid, fc, gt) == (1, 0, 1, 3, 265) and ln == len(res) - 6
    c = ModbusTcpClient(H, port=P, timeout=2); c.connect()
    r = c.read_holding_registers(0, count=1, device_id=1)
    assert r.registers == [265]
    kq["dien_giai_265"] = {"x0.1 degC": 26.5, "rpm": 265, "x0.01 bar": 2.65}
    # 2
    kq["do_tre_ms"] = {}
    for ck, n in ((1000, 30), (200, 150), (50, 600)):
        c.read_holding_registers(0, count=1, device_id=1)
        d, t0 = [], time.perf_counter()
        for i in range(n):
            a = time.perf_counter()
            assert c.read_holding_registers(0, count=1, device_id=1).registers == [265]
            d.append((time.perf_counter() - a) * 1000)
            time.sleep(max(0, t0 + (i + 1) * ck / 1000 - time.perf_counter()))
        kq["do_tre_ms"][str(ck)] = dict(so_lan=n, p50=round(phan_vi(d, .5), 3), p95=round(phan_vi(d, .95), 3), lon_nhat=round(max(d), 3))
        log("chu kỳ", ck, "ms", kq["do_tre_ms"][str(ck)])
    # 3
    le, gop = [], []
    for _ in range(100):
        a = time.perf_counter()
        v1 = [c.read_holding_registers(i, count=1, device_id=1).registers[0] for i in range(20)]
        b = time.perf_counter()
        v2 = c.read_holding_registers(0, count=20, device_id=1).registers
        le.append((b - a) * 1000); gop.append((time.perf_counter() - b) * 1000)
        assert v1 == v2 == [265] + list(range(1, 20))
    kq["doc_20"] = dict(le=dict(yeu_cau=20, byte_hai_chieu=20 * (12 + 11), p50_ms=round(phan_vi(le, .5), 3)), gop=dict(yeu_cau=1, byte_hai_chieu=12 + 9 + 40, p50_ms=round(phan_vi(gop, .5), 3)))
    log("20 thanh ghi", kq["doc_20"])
    # 5
    r = c.read_holding_registers(9000, count=1, device_id=1)
    kq["dia_chi_sai"] = dict(la_loi=r.isError(), ma_ngoai_le=getattr(r, "exception_code", None))
    log("offset 9000", kq["dia_chi_sai"])
    c.close()
    # 4
    with socket.create_server((H, 5021)):
        x = ModbusTcpClient(H, port=5021, timeout=0.5, retries=0); x.connect()
        a = time.perf_counter()
        try:
            r = x.read_holding_registers(0, count=1, device_id=1); kt = "lỗi" if r.isError() else r.registers
        except ModbusException as e:
            kt = "逾時 " + type(e).__name__
        kq["timeout"] = dict(dat_s=0.5, do_duoc_s=round(time.perf_counter() - a, 3), ket_qua=str(kt))
        x.close()
    log("timeout", kq["timeout"])
    log.luu(kq)
finally:
    sv.terminate()
