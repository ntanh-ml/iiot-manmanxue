"""Cổng trung chuyển TCP trên loopback cho demo: đếm byte hai chiều, và cố ý gây lỗi mạng (chỉ giữa hai chương trình của chính mình)."""
import socket, threading


class Proxy:
    def __init__(self, cong, dich):
        self.dich, self.len, self.xuong = dich, 0, 0   # len = byte khách -> máy chủ, xuong = ngược lại
        self.cam = False       # True: giữ kết nối nhưng không chuyển gì (mạng im lặng)
        self.cat_len = self.cat_xuong = None   # loại gói MQTT (số) -> nuốt gói đó rồi cắt kết nối, một lần
        self.da_cat = 0
        self.ghi = None        # bytearray: chép lại byte đi qua
        self.s = socket.create_server(("127.0.0.1", cong)); self.ss = []
        threading.Thread(target=self._nhan, daemon=True).start()

    def _nhan(self):
        while True:
            try: a, _ = self.s.accept()
            except OSError: return
            try: b = socket.create_connection(self.dich)
            except OSError: a.close(); continue
            for x in (a, b): x.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.ss += [a, b]
            threading.Thread(target=self._bom, args=(a, b, True), daemon=True).start()
            threading.Thread(target=self._bom, args=(b, a, False), daemon=True).start()

    def _bom(self, a, b, di_len):
        try:
            while (d := a.recv(65536)):
                cat = self.cat_len if di_len else self.cat_xuong
                if cat is not None and d[0] >> 4 == cat:
                    if di_len: self.cat_len = None
                    else: self.cat_xuong = None
                    self.da_cat += 1; break
                while self.cam: threading.Event().wait(0.05)
                if self.ghi is not None: self.ghi += d
                if di_len: self.len += len(d)
                else: self.xuong += len(d)
                b.sendall(d)
        except OSError: pass
        for x in (a, b):
            try: x.shutdown(2)
            except OSError: pass
            x.close()

    def dong(self):
        self.cam = False; self.s.close()
        for x in self.ss:
            try: x.close()
            except OSError: pass
