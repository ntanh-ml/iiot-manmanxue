"""Dùng chung cho demo IIoT: ghi <iNN-...>/data/iNN.json + iNN_log.txt."""
import glob, json, os, platform, sys, time

GOC = os.path.abspath(os.path.dirname(__file__))  # gốc repo


class Log:
    def __init__(self, ma):
        tap = glob.glob(os.path.join(GOC, ma + "-*"))[0]
        self.ma, self.dir = ma, os.path.join(tap, "data")
        os.makedirs(self.dir, exist_ok=True)
        self.f = open(os.path.join(self.dir, ma + "_log.txt"), "w", encoding="utf-8", newline="\n")
        self("bắt đầu", time.strftime("%Y-%m-%d %H:%M:%S"), "Python", platform.python_version())

    def __call__(self, *a):
        s = time.strftime("[%H:%M:%S] ") + " ".join(str(x) for x in a)
        print(s, flush=True)
        self.f.write(s + "\n"); self.f.flush()

    def luu(self, kq):
        kq = {"nhan": "模擬資料，非實廠數據", "chay_luc": time.strftime("%Y-%m-%d %H:%M:%S"), "python": platform.python_version(), **kq}
        p = os.path.join(self.dir, self.ma + ".json")
        json.dump(kq, open(p, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
        self("đã ghi", os.path.relpath(p, GOC))


def phan_vi(xs, q):
    xs = sorted(xs)
    if not xs:
        return None
    k = (len(xs) - 1) * q
    i = int(k)
    return xs[i] + (xs[min(i + 1, len(xs) - 1)] - xs[i]) * (k - i)


sys.stdout.reconfigure(encoding="utf-8")
