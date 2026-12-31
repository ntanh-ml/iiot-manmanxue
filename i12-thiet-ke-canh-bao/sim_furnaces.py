"""實作 03 模擬程式：三台模擬爐 Sim_Furnace_01–03，每秒各送一筆 temperature_c 到自己電腦上的 ThingsBoard（MQTT 1884）。
模擬資料，非實廠數據；只連 127.0.0.1。

先把三台設備的存取權杖放進環境變數（不要寫進檔案）：
    $env:TB_TOKEN_01 = '<Sim_Furnace_01 的權杖>'   # 02、03 一樣
    pip install paho-mqtt==2.2.0
    python sim_furnaces.py

執行中輸入下面的字再按 Enter，改變 Sim_Furnace_01 的溫度（另外兩台一直維持在 851.5 °C 附近）：
    up    拉到 876 °C（超過 870，觸發警報；至少維持 40 秒）
    mid   降到 865 °C（夾在 870 和 860 中間，看遲滯）
    down  降到 855 °C（低於 860，警報解除）
    base  回到 851.5 °C
    q     結束
"""
import argparse
import json
import os
import random
import sys
import threading
import time

HOST, PORT, TOPIC = "127.0.0.1", 1884, "v1/devices/me/telemetry"
BASE = 851.5
TARGETS = {"up": 876.0, "mid": 865.0, "down": 855.0, "base": BASE}
RAMP = 2.0        # 每秒最多變化 2 °C，畫面上看得到爬升
NOISE = 0.4       # 量測抖動 ±0.4 °C
HIGH = 870.0      # 練習用門檻，只用來在終端機計時


def step(now, target):
    """朝目標走一步（每秒最多 RAMP）。"""
    d = target - now
    return target if abs(d) <= RAMP else now + (RAMP if d > 0 else -RAMP)


def connect(name, token):
    import paho.mqtt.client as mqtt
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    c.username_pw_set(token)

    ok = {"now": False}

    def on_connect(_c, _u, _f, rc, _p):
        ok["now"] = not rc.is_failure
        print(f"{name}：" + ("已連線" if not rc.is_failure else f"連線被拒（{rc}），請檢查權杖是不是這一台的"))

    def on_disconnect(_c, _u, _f, rc, _p):
        if rc.is_failure and ok["now"]:
            ok["now"] = False
            print(f"{name}：連線中斷，資料先留在記憶體，重連後補送；這時關掉程式就會遺失")

    c.on_connect = on_connect
    c.on_disconnect = on_disconnect
    try:
        c.connect(HOST, PORT, keepalive=30)
    except OSError as e:
        sys.exit(f"連不到 {HOST}:{PORT}（{e}）。ThingsBoard 啟動了嗎？")
    c.loop_start()
    return c


def main():
    try:
        sys.stdout.reconfigure(errors="replace")
    except AttributeError:
        pass
    ap = argparse.ArgumentParser(description="實作 03：三台模擬爐")
    ap.add_argument("--furnaces", type=int, default=3, help="模擬幾台（1–4），預設 3")
    ap.add_argument("--dry-run", action="store_true", help="只印數字，不連線")
    ap.add_argument("--seconds", type=int, default=0, help="跑幾秒後自動結束（0 = 一直跑）")
    a = ap.parse_args()

    names = [f"Sim_Furnace_{i:02d}" for i in range(1, a.furnaces + 1)]
    tokens = {n: os.environ.get("TB_TOKEN_" + n[-2:], "").strip() for n in names}
    if not a.dry_run:
        missing = ["TB_TOKEN_" + n[-2:] for n in names if not tokens[n]]
        if missing:
            sys.exit("缺少環境變數：" + "、".join(missing))
    clients = {} if a.dry_run else {n: connect(n, tokens[n]) for n in names}

    state = {"target": BASE, "quit": False}

    def keyboard():
        for line in sys.stdin:
            cmd = line.strip().lower()
            if cmd == "q":
                state["quit"] = True
                return
            if cmd in TARGETS:
                state["target"] = TARGETS[cmd]
                print(f">> Sim_Furnace_01 目標 {TARGETS[cmd]:.1f} °C")
            elif cmd:
                print("可以輸入：up / mid / down / base / q")

    threading.Thread(target=keyboard, daemon=True).start()
    print("開始送資料。輸入 up / mid / down / base / q 再按 Enter。")

    rnd = random.Random(2212)
    level = BASE
    n, over_since = 0, None
    start = time.monotonic()
    try:
        while not state["quit"] and not (a.seconds and n >= a.seconds):
            level = step(level, state["target"])
            vals = {}
            for i, name in enumerate(names):
                center = level if i == 0 else BASE
                vals[name] = round(center + rnd.uniform(-NOISE, NOISE), 1)
                if clients:
                    # 帶上量測時間：斷線補送的舊資料才不會全部記成「重連那一刻」
                    clients[name].publish(TOPIC, json.dumps({"ts": int(time.time() * 1000), "values": {"temperature_c": vals[name]}}), qos=1)
            v1 = vals[names[0]]
            now = time.monotonic()
            over_since = (over_since if over_since is not None else now) if v1 > HIGH else None
            if n % 5 == 0 or a.dry_run:
                extra = f"｜01 超過 {HIGH:.0f} °C 已 {now - over_since:.0f} 秒" if over_since is not None else ""
                print("  ".join(f"{k[-2:]}={v:.1f}" for k, v in vals.items()) + extra, flush=True)
            n += 1
            time.sleep(max(0.0, start + n - time.monotonic()))  # 對齊每秒一筆，不累積誤差
    except KeyboardInterrupt:
        pass
    for c in clients.values():
        c.loop_stop()
        c.disconnect()
    print("結束。")


if __name__ == "__main__":
    main()
