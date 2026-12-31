"""i15 Chứng chỉ, mã hóa, quyền tối thiểu. Thiết kế (viết TRƯỚC khi chạy, 9/12/2026). Chỉ loopback, tài khoản / chứng chỉ giả sinh mới mỗi lần chạy.
MQTT (Mosquitto 2.0.23): CA lab ký chứng chỉ máy chủ "localhost". Hai tài khoản: source (được phát demo/line-a/+/telemetry), viewer (chỉ được đăng ký chủ đề đó).
 m1 viewer + CA đúng -> nối, đăng ký, nhận tin của source.  m2 viewer thử PHÁT lên chính chủ đề đó -> mã trả lời? bên nhận khác (source không nghe; dùng kiem = tài khoản giám sát chỉ đọc) có thấy không?
 m3 viewer đăng ký chủ đề ngoài quyền -> có nhận được tin không?  m4 client KHÔNG có CA lab.  m5 sai tên máy chủ.  m6 chứng chỉ máy chủ đã hết hạn (cổng 8884).  m7 sai mật khẩu.
 m8 nhìn byte đi qua (proxy của mình, lưu lượng của mình): cổng không mã hóa vs cổng TLS, có đọc được chữ "temperature_c" không.
 m10 đối chứng một yếu tố cho câu đố: cổng 8885 = TLS + mật khẩu như cổng chính nhưng KHÔNG ACL, viewer thử phát.
OPC UA (asyncua, Basic256Sha256 SignAndEncrypt là chính sách duy nhất, danh sách tin cậy): biến Temperature khai báo ghi được nhưng UserAccessLevel chỉ đọc.
 o1 client tin cậy vai viewer đọc.  o2 viewer ghi.  o3 client tin cậy vai kỹ sư ghi.  o4 client có chứng chỉ KHÔNG trong danh sách tin cậy.  o5 client không bảo mật (None).
Kết quả thế nào ghi thế ấy.
"""
import asyncio, datetime as dt, ipaddress, json, logging, os, pathlib, ssl, subprocess, sys, threading, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
import paho.mqtt.client as mqtt
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization as se
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID as EK, NameOID
from chung import Log
from proxy import Proxy
logging.disable(logging.CRITICAL)
L = pathlib.Path(HERE, "lab"); L.mkdir(exist_ok=True); NOW = dt.datetime.now(dt.timezone.utc); D = dt.timedelta(days=1)
import secrets
MK = {u: secrets.token_urlsafe(12) for u in ("source", "viewer", "kiem")}
ten = lambda n: x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, n)])
pem = lambda k: k.private_bytes(se.Encoding.PEM, se.PrivateFormat.PKCS8, se.NoEncryption())

def chung_chi(cn, tu, den, ky=None, ca=False):
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048); kk, issuer = (ky if ky else (k, ten(cn)))
    b = x509.CertificateBuilder().subject_name(ten(cn)).issuer_name(issuer).public_key(k.public_key()).serial_number(x509.random_serial_number()).not_valid_before(tu).not_valid_after(den).add_extension(x509.BasicConstraints(ca, None), True)
    if not ca: b = b.add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), False).add_extension(x509.ExtendedKeyUsage([EK.SERVER_AUTH]), False)
    return k, b.sign(kk, hashes.SHA256())

def chuan_bi():
    ck, ca = chung_chi("Lab CA (demo)", NOW - D, NOW + 30 * D, ca=True)
    for ten_, tu, den in (("may_chu", NOW - D, NOW + 7 * D), ("het_han", NOW - 10 * D, NOW - D)):
        k, c = chung_chi("localhost", tu, den, (ck, ca.subject)); (L / f"{ten_}.key").write_bytes(pem(k)); (L / f"{ten_}.crt").write_bytes(c.public_bytes(se.Encoding.PEM))
    (L / "ca.crt").write_bytes(ca.public_bytes(se.Encoding.PEM))
    (L / "mk").write_text("".join(f"{u}:{p}\n" for u, p in MK.items()), newline="\n")
    (L / "acl").write_text("user source\ntopic write demo/line-a/+/telemetry\ntopic write demo/line-a/+/status\nuser viewer\ntopic read demo/line-a/+/telemetry\nuser kiem\ntopic read demo/#\n", newline="\n")
    chung = "allow_anonymous false\npassword_file /tmp/lab/mk\n"
    tls = lambda c: f"certfile /tmp/lab/{c}.crt\nkeyfile /tmp/lab/{c}.key\n"
    (L / "m.conf").write_text("per_listener_settings true\n" + "listener 8883\n" + chung + "acl_file /tmp/lab/acl\n" + tls("may_chu") + "listener 8884\n" + chung + "acl_file /tmp/lab/acl\n" + tls("het_han") + "listener 1883\n" + chung + "listener 8885\n" + chung + tls("may_chu"), newline="\n")

def noi(u, cong, ca="ca.crt", host="localhost", mk=None, tls=True, on=None, sub=None):
    r = {}; ev = threading.Event()
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=u + str(time.time()), protocol=mqtt.MQTTv5, reconnect_on_failure=False); c.username_pw_set(u, mk or MK[u]); c.on_message = on
    def oc(cl, ud, f, rc, p): r["ma"] = str(rc); ev.set()
    c.on_connect = oc; c.on_publish = lambda cl, ud, mid, rc, p: r.update(phat=str(rc)); c.on_subscribe = lambda cl, ud, mid, rcs, p: r.update(dang_ky=str(rcs[0]))
    if tls: c.tls_set_context(ssl.create_default_context(cafile=str(L / ca) if ca else None))
    try: c.connect(host, cong)
    except Exception as e: return None, {"noi": False, "loi": f"{type(e).__name__}: {e}"[:160]}
    c.loop_start(); ev.wait(5); r["noi"] = r.get("ma") == "Success"
    if r["noi"] and sub: c.subscribe(sub, 1); time.sleep(.5)
    return c, r

def phan_mqtt(kq, log):
    T = "demo/line-a/sim-furnace-01/telemetry"; tin = json.dumps({"temperature_c": 850.2})
    nhan, nk = [], []
    v, rv = noi("viewer", 8893, sub=T, on=lambda c, u, m: nhan.append(m.payload.decode())); k, _ = noi("kiem", 8893, sub="demo/#", on=lambda c, u, m: nk.append(m.payload.decode())); s, rs = noi("source", 8893)
    s.publish(T, tin, 1); time.sleep(1); kq["m1"] = dict(noi=rv["noi"], dang_ky=rv.get("dang_ky"), viewer_nhan=len(nhan), source_phat=rs.get("phat"))
    nk.clear(); v.publish(T, "999", 1); time.sleep(1); kq["m2"] = dict(tra_loi=rv.get("phat"), ben_khac_thay=len(nk))
    n3 = []; v3, r3 = noi("viewer", 8893, sub="demo/line-a/sim-furnace-01/status", on=lambda c, u, m: n3.append(1)); nk.clear(); s.publish("demo/line-a/sim-furnace-01/status", "online", 1); time.sleep(1); kq["m3"] = dict(dang_ky=r3.get("dang_ky"), viewer_nhan=len(n3), kiem_nhan=len(nk)); v3.disconnect()
    _, kq["m4_khong_co_CA"] = noi("viewer", 8893, ca=None); _, kq["m5_sai_ten"] = noi("viewer", 8893, host="127.0.0.1"); _, kq["m6_het_han"] = noi("viewer", 8894); _, kq["m7_sai_mat_khau"] = noi("viewer", 8893, mk="sai")
    kq["m8"] = {}
    for nhan_, dich, tls in (("khong_ma_hoa", 1897, False), ("TLS", 8893, True)):
        px = Proxy(8898, ("127.0.0.1", dich)); px.ghi = bytearray(); c, r = noi("source", 8898, tls=tls); c.publish(T, tin, 1); time.sleep(1); c.disconnect(); time.sleep(.3)
        kq["m8"][nhan_] = dict(noi=r["noi"], byte=len(px.ghi), thay_chu_temperature_c=b"temperature_c" in px.ghi, thay_mat_khau=MK["source"].encode() in px.ghi); px.dong()
    c, r = noi("viewer", 8895); nk2 = []; k2, _ = noi("kiem", 8895, sub="demo/#", on=lambda c, u, m: nk2.append(1))
    c.publish(T, "999", 1); time.sleep(1); kq["m10_TLS_khong_ACL"] = dict(noi=r["noi"], viewer_phat=r.get("phat"), ben_khac_thay=len(nk2))
    for a, b in kq.items(): log(a, b)

async def phan_opcua(kq, log):
    from asyncua import Client, Server, ua
    from asyncua.crypto.cert_gen import generate_private_key, generate_self_signed_app_certificate
    from asyncua.crypto.permission_rules import UserRole
    from asyncua.crypto.security_policies import SecurityPolicyBasic256Sha256 as SP
    from asyncua.crypto.truststore import TrustStore
    from asyncua.crypto.validator import CertificateValidator, CertificateValidatorOptions as O
    from asyncua.server.user_managers import CertificateUserManager
    tin = L / "tin"; tin.mkdir(exist_ok=True); U = "opc.tcp://localhost:4855/demo/"
    for n in ("srv", "viewer", "kysu", "la"):
        k = generate_private_key(); c = generate_self_signed_app_certificate(k, n, {"commonName": n}, [x509.UniformResourceIdentifier(f"urn:demo:{n}"), x509.DNSName("localhost")], extended=[EK.CLIENT_AUTH, EK.SERVER_AUTH], days=7)
        (L / f"{n}.pem").write_bytes(pem(k)); (L / f"{n}.der").write_bytes(c.public_bytes(se.Encoding.DER))
        if n in ("viewer", "kysu"): (tin / f"{n}.der").write_bytes(c.public_bytes(se.Encoding.DER))
    um = CertificateUserManager(); await um.add_role(L / "viewer.der", UserRole.User, "viewer"); await um.add_role(L / "kysu.der", UserRole.Admin, "kysu")
    s = Server(user_manager=um); await s.init(); await s.set_application_uri("urn:demo:srv"); s.set_endpoint(U); s.set_security_policy([ua.SecurityPolicyType.Basic256Sha256_SignAndEncrypt])
    await s.load_certificate(L / "srv.der"); await s.load_private_key(L / "srv.pem"); ts = TrustStore([tin], []); await ts.load(); s.set_certificate_validator(CertificateValidator(O.TRUSTED_VALIDATION | O.PEER_CLIENT, ts))
    o = await s.nodes.objects.add_object(ua.NodeId("Sim_Furnace_01", 2), ua.QualifiedName("Sim_Furnace_01", 2)); T = await o.add_variable(ua.NodeId("Temperature", 2), ua.QualifiedName("Temperature", 2), 850.2)
    await T.write_attribute(ua.AttributeIds.AccessLevel, ua.DataValue(ua.Variant(3, ua.VariantType.Byte))); await T.write_attribute(ua.AttributeIds.UserAccessLevel, ua.DataValue(ua.Variant(1, ua.VariantType.Byte)))
    async def thu(n, ghi=None):
        c = Client(U, timeout=5)
        try:
            if n: c.application_uri = f"urn:demo:{n}"; await c.set_security(SP, str(L / f"{n}.der"), str(L / f"{n}.pem"), server_certificate=str(L / "srv.der"), mode=ua.MessageSecurityMode.SignAndEncrypt)
            async with c:
                x = c.get_node(ua.NodeId("Temperature", 2)); r = {"noi": True, "doc": await x.read_value()}
                if ghi is not None:
                    try: await x.write_value(ghi); r["ghi"] = "được"
                    except Exception as e: r["ghi"] = f"bị từ chối: {type(e).__name__}"
                return r
        except Exception as e: return {"noi": False, "loi": f"{type(e).__name__}: {e}"[:160]}
    async with s:
        kq["o1_o2_viewer"] = await thu("viewer", 999.0); kq["o3_kysu"] = await thu("kysu", 860.0); kq["o4_chung_chi_la"] = await thu("la"); kq["o5_khong_bao_mat"] = await thu(None); kq["endpoints"] = [(e.SecurityMode.name, e.SecurityPolicyUri.split("#")[-1]) for e in await Client(U).connect_and_get_server_endpoints()]
    for a, b in kq.items(): log(a, b)

def main():
    log = Log("i15"); kq = {"mqtt": {}, "opcua": {}, "broker": "eclipse-mosquitto:2.0.23"}; chuan_bi()
    dc = lambda *a: subprocess.run(["docker", "compose", *a], cwd=HERE, capture_output=True, text=True)
    dc("down"); r = dc("up", "-d"); assert r.returncode == 0, r.stderr; time.sleep(4)
    try: phan_mqtt(kq["mqtt"], log)
    finally: log(dc("logs", "--tail", "12").stdout[-1200:]); dc("down")
    asyncio.run(phan_opcua(kq["opcua"], log)); log.luu(kq); os._exit(0)
main()
