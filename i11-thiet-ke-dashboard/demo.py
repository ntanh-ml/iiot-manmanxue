"""i11 Thiết kế dashboard: hai bố cục từ CÙNG dữ liệu giả. Thiết kế (viết TRƯỚC khi chạy, 10/12/2026).
Chỉ ThingsBoard CE 4.4.2 tự dựng ở 127.0.0.1:8090 (tb/), tài khoản demo tenant, dữ liệu giả, tên thiết bị giả.
Dữ liệu: 2 dây chuyền × 6 thiết bị (Sim_i11_A01..A06, Sim_i11_B01..B06), nhiệt độ °C + áp suất bar, 1 điểm / 30 s trong 60 phút trước.
 - A04: 15 phút cuối nhiệt độ tăng 62 -> ~92 °C, vượt ngưỡng tự đặt 85 °C -> tạo 1 cảnh báo 「高溫」 (REST).
 - B03: dữ liệu NGỪNG (không gửi gì trong lúc chạy). Mọi thiết bị inactivityTimeout = 60 s (tự đặt cho lab).
 - 10 thiết bị còn lại: tiếp tục gửi điểm mới mỗi 5 s trong lúc đo (luồng nền), giá trị bình thường.
Bố cục A 「一整頁曲線」: 12 biểu đồ chuỗi thời gian, mỗi thiết bị một biểu đồ, lưới 3 cột.
Bố cục B 「總覽 + 細節」: trang tổng quan = 1 bảng (tên, trạng thái chữ + ký hiệu, nhiệt độ, áp suất, cập nhật cuối; dòng bất thường nền đỏ nhạt,
  dòng quá hạn nền xám); bấm dòng -> trang chi tiết của đúng thiết bị: biểu đồ nhiệt độ có vạch ngưỡng 85 °C, biểu đồ áp suất riêng
  (khác đơn vị -> không chung trục), bảng cảnh báo của thiết bị đó.
Đo (máy đo, không phải người):
 M1 khung 1920×1080 không cuộn: số widget mỗi bố cục; số biểu đồ thấy trọn ở A; biểu đồ A04 (A) / dòng A04, B03 (B) có nằm trong khung không.
 M2 bố cục B: bấm dòng A04 -> có sang trang chi tiết không, URL / tiêu đề có đúng A04 không, thời gian từ bấm tới khi biểu đồ có nét (ms).
 M3 dữ liệu ngừng: B03 chuyển active=false sau bao lâu kể từ điểm cuối (đọc thuộc tính server); trang B hiện B03 là 「資料過期」, khác 「異常」 của A04,
    và có giờ cập nhật cuối. Bố cục A: B03 chỉ thấy đường dừng (không có chữ) — ghi đúng như ảnh.
 M4 ảnh chụp (trình duyệt headless riêng, hồ sơ trống, không đăng nhập gì khác): A, B tổng quan, B chi tiết A04, B chi tiết B03.
KHÔNG đo: người tìm ra thiết bị bất thường mất bao lâu, đúng / sai -> không đo trong lab này.
"""
import json, os, random, subprocess, sys, threading, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
from chung import Log

log = Log("i11")
ANH = os.path.join(HERE, "data", "anh")
TB = "http://127.0.0.1:8090"; TOKEN = None; REFRESH = None
NGUONG = 85.0; TEN = [f"Sim_i11_{l}{i:02d}" for l in "AB" for i in range(1, 7)]
DUNG = threading.Event()


def tb(method, path, body=None, auth=True):
    rq = urllib.request.Request(TB + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                headers={"Content-Type": "application/json", **({"X-Authorization": "Bearer " + TOKEN} if auth and TOKEN else {})})
    with urllib.request.urlopen(rq, timeout=20) as r:
        t = r.read(); return json.loads(t) if t else None


def uid():
    import uuid; return str(uuid.uuid4())


def gia_tri(ten, k, n):
    """điểm thứ k trong n điểm lịch sử (k = n-1 là mới nhất)."""
    r = random.Random(hash((ten, k)) & 0xffffffff)
    goc = {"A": 60.0, "B": 58.0}[ten[8]] + int(ten[-2:]) * 0.7
    t = goc + 1.2 * r.gauss(0, 1)
    if ten == "Sim_i11_A04" and k > n - 30: t = 62 + (k - (n - 30)) * 1.0 + 0.6 * r.gauss(0, 1)
    p = 2.0 + int(ten[-2:]) * 0.05 + 0.04 * r.gauss(0, 1)
    return round(t, 1), round(p, 2)


def key(name, label, color, units, decimals):
    return {"name": name, "type": "timeseries", "label": label, "color": color, "settings": {}, "units": units, "decimals": decimals, "_hash": random.random()}


def chart(alias, title, k, units, nguong=None):
    st = {"showLegend": True, "legendConfig": {"direction": "column", "position": "top", "sortDataKeys": False, "showMin": False, "showMax": False, "showAvg": False, "showTotal": False, "showLatest": True},
          "thresholds": [], "dataZoom": False, "stack": False, "showTooltip": True, "tooltipTrigger": "axis",
          "yAxes": {"default": {"units": units, "decimals": 1, "show": True, "label": units, "position": "left", "showTickLabels": True, "showTicks": True, "showLine": True, "showSplitLines": True, "id": "default", "order": 0}},
          "xAxis": {"show": True, "showTickLabels": True, "showTicks": True, "showLine": True, "showSplitLines": False}, "animation": {"animation": False}}
    if nguong is not None:
        st["thresholds"] = [{"type": "constant", "value": nguong, "yAxisId": "default", "units": units, "decimals": 0, "lineColor": "#c62828", "lineType": "dashed", "lineWidth": 2,
                             "startSymbol": "none", "startSymbolSize": 5, "endSymbol": "none", "endSymbolSize": 5, "showLabel": True, "labelPosition": "insideEndTop",
                             "labelFont": {"family": "Roboto", "size": 13, "sizeUnit": "px", "style": "normal", "weight": "600", "lineHeight": "1"}, "labelColor": "#c62828",
                             "enableLabelBackground": True, "labelBackground": "rgba(255,255,255,0.85)"}]
    return {"typeFullFqn": "system.time_series_chart", "type": "timeseries", "config": {
        "datasources": [{"type": "entity", "entityAliasId": alias, "dataKeys": k}], "showTitle": True, "title": title, "useDashboardTimewindow": True,
        "settings": st, "units": units, "decimals": 1, "backgroundColor": "#ffffff", "color": "rgba(0,0,0,0.87)", "padding": "8px", "dropShadow": True,
        "enableFullscreen": False, "actions": {}, "showTitleIcon": False, "titleStyle": {"fontSize": "16px", "fontWeight": 500}, "configMode": "advanced"}}


def alias_ten(ten, multi=False, ten_alias=None):
    a = uid(); return a, {"id": a, "alias": ten_alias or ten, "filter": {"type": "entityName", "entityType": "DEVICE", "entityNameFilter": ten, "resolveMultiple": multi}}


def grid(): return {"backgroundColor": "#eceff1", "columns": 24, "margin": 10, "outerMargin": True, "backgroundSizeMode": "100%"}


def dash_A():
    w, al, lay = {}, {}, {}
    for i, ten in enumerate(TEN):
        a, ad = alias_ten(ten); al[a] = ad; wid = uid()
        w[wid] = {**chart(a, ten, [key("temperature_c", "溫度", "#1565c0", "°C", 1), key("pressure_bar", "壓力", "#ef6c00", "bar", 2)], ""), "id": wid,
                  "sizeX": 8, "sizeY": 6, "row": (i // 3) * 6, "col": (i % 3) * 8}
        lay[wid] = {"sizeX": 8, "sizeY": 6, "row": (i // 3) * 6, "col": (i % 3) * 8}
    return {"title": "i11 版面 A：一整頁曲線（模擬資料）", "configuration": {"widgets": w, "entityAliases": al, "filters": {},
            "states": {"default": {"name": "一整頁曲線", "root": True, "layouts": {"main": {"widgets": lay, "gridSettings": grid()}}}},
            "timewindow": {"selectedTab": 0, "realtime": {"realtimeType": 0, "timewindowMs": 3600000, "interval": 30000}, "aggregation": {"type": "NONE", "limit": 50000}},
            "settings": {"stateControllerId": "entity", "showTitle": True, "showDashboardsSelect": False, "showEntitiesSelect": False, "showDashboardTimewindow": True, "showDashboardExport": False, "toolbarAlwaysOpen": True}}}


TRANG_THAI = r"""var t = parseFloat(entity['溫度']);
if (value === false || value === 'false') return '<b style="color:#455a64">⏸ 資料過期' + (t > %s ? '（最後值高溫）' : '') + '</b>';
if (isNaN(t)) return '<b style="color:#8d6e00">？ 沒有溫度</b>';
if (t > %s) return '<b style="color:#c62828">▲ 異常：高溫</b>';
return '<span style="color:#2e7d32">● 正常</span>';""" % (NGUONG, NGUONG)   # sửa 24/12: không có số nhiệt độ thì không được báo 「正常」; quá hạn vẫn nêu giá trị cuối vượt ngưỡng
CAP_NHAT = r"""if (!value) return '';
var d = new Date(Number(value)); var m = Math.round((Date.now() - Number(value)) / 60000);
function p(x){return (x<10?'0':'')+x;}
return p(d.getHours())+':'+p(d.getMinutes())+':'+p(d.getSeconds()) + (m >= 1 ? '（' + m + ' 分鐘前）' : '');"""
DONG = r"""var a = entity['狀態']; var t = parseFloat(entity['溫度']);
if (a === false || a === 'false') return {backgroundColor: '#e0e0e0', color: '#455a64'};
if (isNaN(t)) return {backgroundColor: '#fff8e1'};
if (t > %s) return {backgroundColor: '#ffcdd2'};
return {};""" % NGUONG


def cot(name, typ, label, units=None, dec=None, noi_dung=None):
    s = {"columnWidth": "0px", "useCellStyleFunction": False, "cellStyleFunction": "", "useCellContentFunction": bool(noi_dung), "cellContentFunction": noi_dung or ""}
    return {"name": name, "type": typ, "label": label, "color": "#607d8b", "settings": s, "units": units, "decimals": dec, "_hash": random.random()}


def dash_B():
    a_all, ad_all = alias_ten("Sim_i11_", True, "全部模擬設備"); a_st = uid()
    al = {a_all: ad_all, a_st: {"id": a_st, "alias": "選到的設備", "filter": {"type": "stateEntity", "resolveMultiple": False, "stateEntityParamName": None, "defaultStateEntity": None}}}
    wt = uid(); w = {}
    w[wt] = {"typeFullFqn": "system.cards.entities_table", "type": "latest", "id": wt, "sizeX": 24, "sizeY": 11, "row": 0, "col": 0, "config": {
        "datasources": [{"type": "entity", "entityAliasId": a_all, "dataKeys": [
            cot("name", "entityField", "設備"), cot("active", "attribute", "狀態", noi_dung=TRANG_THAI),
            cot("temperature_c", "timeseries", "溫度", "°C", 1), cot("pressure_bar", "timeseries", "壓力", "bar", 2),
            cot("lastActivityTime", "attribute", "最後更新", noi_dung=CAP_NHAT)]}],
        "showTitle": True, "title": "產線總覽（點一列看細節）", "backgroundColor": "#ffffff", "color": "rgba(0,0,0,0.87)", "padding": "4px", "dropShadow": True,
        "settings": {"entitiesTitle": "產線總覽", "enableSearch": False, "enableSelectColumnDisplay": False, "enableStickyHeader": True, "enableStickyAction": False,
                     "reserveSpaceForHiddenAction": "false", "displayEntityName": False, "displayEntityLabel": False, "displayEntityType": False, "displayPagination": False,
                     "defaultPageSize": 20, "defaultSortOrder": "設備", "useRowStyleFunction": True, "rowStyleFunction": DONG},
        "actions": {"rowClick": [{"id": uid(), "name": "看細節", "icon": "more_horiz", "type": "openDashboardState", "targetDashboardStateId": "detail",
                                  "setEntityId": True, "stateEntityParamName": None, "openRightLayout": False, "openInSeparateDialog": False, "openInPopover": False}]},
        "titleStyle": {"fontSize": "16px", "fontWeight": 500}, "enableFullscreen": False, "showTitleIcon": False, "configMode": "advanced"}}
    w1, w2, w3 = uid(), uid(), uid()
    w[w1] = {**chart(a_st, "${entityName} 溫度", [key("temperature_c", "溫度", "#1565c0", "°C", 1)], "°C", NGUONG), "id": w1}
    w[w2] = {**chart(a_st, "${entityName} 壓力", [key("pressure_bar", "壓力", "#ef6c00", "bar", 2)], "bar"), "id": w2}
    ad = json.loads(tb("GET", "/api/widgetType?fqn=system.alarm_widgets.alarms_table")["descriptor"]["defaultConfig"])
    TEN_COT = {"createdTime": "發生時間", "originator": "設備", "type": "類型", "severity": "嚴重度", "status": "狀態"}
    cot_cb = [dict(k, label=TEN_COT[k["name"]]) for k in (ad.get("alarmSource") or {}).get("dataKeys", []) if k["name"] in TEN_COT]
    ad["settings"].update({"alarmsTitle": "${entityName} 告警", "enableSelection": False, "allowAssign": False, "enableFilter": False})
    ad.update({"alarmSource": {"type": "entity", "entityAliasId": a_st, "dataKeys": cot_cb},
               "title": "${entityName} 告警", "showTitle": True, "useDashboardTimewindow": True, "alarmStatusList": [], "alarmSeverityList": [], "alarmTypeList": []})
    w[w3] = {"typeFullFqn": "system.alarm_widgets.alarms_table", "type": "alarm", "id": w3, "config": ad}
    lay_d = {w1: {"sizeX": 16, "sizeY": 6, "row": 0, "col": 0}, w2: {"sizeX": 16, "sizeY": 5, "row": 6, "col": 0}, w3: {"sizeX": 8, "sizeY": 11, "row": 0, "col": 16}}
    return {"title": "i11 版面 B：總覽 + 細節（模擬資料）", "configuration": {"widgets": w, "entityAliases": al, "filters": {},
            "states": {"default": {"name": "產線總覽", "root": True, "layouts": {"main": {"widgets": {wt: {"sizeX": 24, "sizeY": 11, "row": 0, "col": 0}}, "gridSettings": grid()}}},
                       "detail": {"name": "${entityName} 細節", "root": False, "layouts": {"main": {"widgets": lay_d, "gridSettings": grid()}}}},
            "timewindow": {"selectedTab": 0, "realtime": {"realtimeType": 0, "timewindowMs": 3600000, "interval": 30000}, "aggregation": {"type": "NONE", "limit": 50000}},
            "settings": {"stateControllerId": "entity", "showTitle": True, "showDashboardsSelect": False, "showEntitiesSelect": False, "showDashboardTimewindow": True, "showDashboardExport": False, "toolbarAlwaysOpen": True}}}


def gui(tok, pts):
    urllib.request.urlopen(urllib.request.Request(f"{TB}/api/v1/{tok}/telemetry", data=json.dumps(pts).encode(), method="POST",
                                                  headers={"Content-Type": "application/json"}), timeout=20).read()


def song(toks, n):
    k = n
    while not DUNG.is_set():
        now = int(time.time() * 1000)
        for ten, tk in toks.items():
            if ten == "Sim_i11_B03": continue
            t, p = gia_tri(ten, k if ten != "Sim_i11_A04" else n - 1, n)
            if ten == "Sim_i11_A04": t = round(t + random.Random(k).gauss(0, 0.4), 1)
            try: gui(tk, {"ts": now, "values": {"temperature_c": t, "pressure_bar": p}})
            except Exception as e: log("gửi lỗi", ten, e)
        k += 1; DUNG.wait(5)


def main():
    global TOKEN, REFRESH
    os.makedirs(ANH, exist_ok=True)
    lg = tb("POST", "/api/auth/login", {"username": "tenant@thingsboard.org", "password": "tenant"}, auth=False); TOKEN, REFRESH = lg["token"], lg["refreshToken"]
    # dọn dữ liệu lab của lần chạy trước (thiết bị + dashboard i11 trong ThingsBoard lab, không phải file)
    for ten in TEN:
        try: tb("DELETE", f"/api/device/{tb('GET', f'/api/tenant/devices?deviceName={ten}')['id']['id']}")
        except Exception: pass
    for d in tb("GET", "/api/tenant/dashboards?pageSize=50&page=0&textSearch=i11")["data"]:
        if d["title"].startswith("i11 版面"): tb("DELETE", f"/api/dashboard/{d['id']['id']}")
    try: tb("PUT", "/api/notifications/read")
    except Exception as e: log("đánh dấu thông báo đã đọc: lỗi", e)
    ids, toks = {}, {}
    for ten in TEN:
        try: d = tb("GET", f"/api/tenant/devices?deviceName={ten}")
        except Exception: d = tb("POST", "/api/device", {"name": ten, "type": "i11_sim", "label": f"{ten[8]}線-{ten[-2:]}"})
        ids[ten] = d["id"]["id"]; toks[ten] = tb("GET", f"/api/device/{ids[ten]}/credentials")["credentialsId"]
        tb("POST", f"/api/plugins/telemetry/DEVICE/{ids[ten]}/attributes/SERVER_SCOPE", {"inactivityTimeout": 60000})
    n = 120; now = int(time.time() * 1000)
    for ten in TEN:
        pts = [{"ts": now - (n - 1 - k) * 30000, "values": dict(zip(("temperature_c", "pressure_bar"), gia_tri(ten, k, n)))} for k in range(n)]
        gui(toks[ten], pts)
    t_b03_cuoi = now
    vuot = next(now - (n - 1 - k) * 30000 for k in range(n) if gia_tri("Sim_i11_A04", k, n)[0] > NGUONG)
    tb("POST", "/api/alarm", {"originator": {"entityType": "DEVICE", "id": ids["Sim_i11_A04"]}, "type": "高溫", "severity": "MAJOR", "startTs": vuot,
                              "details": {"nguong_c": NGUONG, "ghi_chu": "模擬資料"}})
    log("dữ liệu", {"thiet_bi": len(TEN), "diem_moi_thiet_bi": n, "A04_vuot_nguong_luc": vuot, "A04_cuoi": gia_tri("Sim_i11_A04", n - 1, n)})
    th = threading.Thread(target=song, args=(toks, n), daemon=True); th.start()
    da = tb("POST", "/api/dashboard", dash_A()); db = tb("POST", "/api/dashboard", dash_B())
    log("dashboard", {"A": da["id"]["id"], "B": db["id"]["id"]})
    # M3: B03 phải thành active=true (nhận lịch sử) rồi mới đo lúc chuyển false
    def b03():
        a = tb("GET", f"/api/plugins/telemetry/DEVICE/{ids['Sim_i11_B03']}/values/attributes/SERVER_SCOPE?keys=active,lastActivityTime")
        return {x["key"]: x["value"] for x in a}
    t0 = time.time(); da_true = False; inact = None; av = {}
    while time.time() - t0 < 300:
        av = b03()
        if av.get("active") is True: da_true = True
        if da_true and av.get("active") is False: inact = round((time.time() * 1000 - av["lastActivityTime"]) / 1000, 1); break
        time.sleep(1)
    log("B03", {"tung_active_true": da_true, "attr_cuoi": av})
    log("B03 inactive sau (s, tính từ điểm cuối)", inact)
    spec = {"jwt": TOKEN, "refresh": REFRESH, "tb": TB, "out": ANH, "A": da["id"]["id"], "B": db["id"]["id"], "id_A04": ids["Sim_i11_A04"], "id_B03": ids["Sim_i11_B03"]}
    os.makedirs(ANH, exist_ok=True); sp = os.path.join(HERE, "data", "i11_spec.json")
    with open(sp, "w", encoding="utf-8") as f: json.dump(spec, f)
    r = subprocess.run(["node", os.path.join(HERE, "chup.mjs"), sp], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    log("chup stdout", r.stdout[-3000:]); log("chup stderr", r.stderr[-1500:])
    DUNG.set(); th.join(10)
    kq = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"loi": r.returncode}
    log.luu({"thingsboard": "4.4.2 CE tự dựng 127.0.0.1:8090, dữ liệu giả", "nguong_c": NGUONG, "inactivity_timeout_s": 60, "M3_ghi_chu": "tính từ lastActivityTime (giờ ThingsBoard nhận tin cuối của B03) tới lần đọc đầu tiên thấy active=false, đọc mỗi 1 s",
             "dashboard": {"A": da["id"]["id"], "B": db["id"]["id"]}, "M3_B03_inactive_sau_s": inact, **kq})


if __name__ == "__main__":
    main()
