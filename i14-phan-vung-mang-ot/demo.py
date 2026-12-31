"""i14 Phân vùng mạng. Thiết kế (viết TRƯỚC khi chạy, 9/12/2026). Docker Compose: ot_net {plc, relay}, it_net {relay, bang}, cả hai "internal".
1. Chia vùng: từ bang thử đúng hai kết nối cố định của chính lab: qua relay (phải có dữ liệu?) và thẳng tới PLC theo tên / theo IP (có nối được không?).
2. Đối chứng không chia vùng (mot_mang.yml: bang thêm ot_net, mọi thứ khác giữ nguyên): thử lại y hệt.
3. Về bản chia vùng, DỪNG relay 15 s: bảng có lấy được dữ liệu không; vòng điều khiển PLC giả có chạy tiếp không (đếm chu kỳ trong log PLC); bật lại relay.
Giới hạn: mạng Docker trên một máy chỉ minh họa ý "chỉ mở đường đã định", không thay tường lửa công nghiệp; không thử tấn công, không quét cổng.
"""
import json, os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from chung import Log
log = Log("i14"); kq = {}
def dc(*a, them=()): return subprocess.run(["docker", "compose", "-f", "docker-compose.yml", *sum((["-f", x] for x in them), []), *a], cwd=HERE, capture_output=True, text=True, encoding="utf-8")
def len_(them=()):
    r = dc("up", "-d", "--build", them=them); assert r.returncode == 0, r.stderr; time.sleep(5)
def thu():
    ip = subprocess.run(["docker", "inspect", "-f", '{{(index .NetworkSettings.Networks "iiot_i14_ot_net").IPAddress}}', "iiot_i14-plc-1"], capture_output=True, text=True).stdout.strip()
    r = json.loads(dc("exec", "-T", "bang", "python", "/app.py", "thu", ip).stdout.strip().splitlines()[-1])
    if r["qua_relay"].get("du_lieu"): r["qua_relay"]["du_lieu"].pop("gateway_time", None)
    return json.loads(json.dumps(r).replace(ip, "<IP PLC>"))
def chu_ky(): return json.loads(dc("logs", "--no-log-prefix", "--tail", "1", "plc").stdout.strip().splitlines()[-1])["chu_ky"]
len_(); kq["1_chia_vung"] = thu(); log("chia vùng", kq["1_chia_vung"])
len_(["mot_mang.yml"]); kq["2_khong_chia_vung"] = thu(); log("không chia vùng", kq["2_khong_chia_vung"])
len_(); a = chu_ky(); t = time.time(); dc("stop", "-t", "2", "relay"); s = thu(); time.sleep(max(0, 15 - (time.time() - t)))
b = chu_ky(); kq["3_dung_relay"] = dict(thu=s, giay=round(time.time() - t, 1), chu_ky_plc_truoc=a, chu_ky_plc_sau=b, chu_ky_them=b - a)
log("dừng relay", kq["3_dung_relay"]); dc("start", "relay"); time.sleep(4); kq["4_bat_lai_relay"] = thu(); log("bật lại", kq["4_bat_lai_relay"])
kq["cong_mo_ra_may_chu"] = dc("ps", "--format", "{{.Name}} {{.Ports}}").stdout.split("\n"); dc("down"); log.luu(kq)
