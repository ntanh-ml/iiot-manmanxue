"""i03 OPC UA. Thiết kế (viết trước khi chạy): server asyncua opc.tcp://127.0.0.1:4850, không mã hóa (chỉ loopback trong lab).
Cây: Objects / DemoPlant / LineA / Sim_Furnace_01 / { Temperature (AnalogItem: EURange + EngineeringUnits °C), Temperature_NoUnit (chỉ giá trị) }, cùng giá trị 26.5.
Client (phiên riêng, qua mạng loopback): duyệt từ Objects, đọc NodeId, BrowseName, DisplayName, Value, DataType, EngineeringUnits; thử ghi -> phải bị từ chối; đăng ký (subscription) 1 lần đổi giá trị.
Ghi lại ĐÚNG những gì client đọc được.
"""
import asyncio, logging, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from chung import Log
import asyncua
from asyncua import Client, Server, ua

logging.disable(logging.CRITICAL)
log = Log("i03")
URL, NS = "opc.tcp://127.0.0.1:4850/demo/", "urn:demo:iiot"


async def main():
    s = Server(); await s.init()
    s.set_endpoint(URL); s.set_server_name("Demo IIoT (lab)")
    s.set_security_policy([ua.SecurityPolicyType.NoSecurity])
    i = await s.register_namespace(NS)
    p = s.nodes.objects
    for ten in ("DemoPlant", "LineA", "Sim_Furnace_01"):
        p = await p.add_object(ua.NodeId("DemoPlant.LineA.Sim_Furnace_01"[: {"DemoPlant": 9, "LineA": 15, "Sim_Furnace_01": 30}[ten]], i), ua.QualifiedName(ten, i))
    T = await p.add_variable(ua.NodeId("DemoPlant.LineA.Sim_Furnace_01.Temperature", i), ua.QualifiedName("Temperature", i), 26.5, ua.VariantType.Double)
    await T.write_attribute(ua.AttributeIds.DisplayName, ua.DataValue(ua.LocalizedText("爐溫", "zh-TW")))
    eu = ua.EUInformation(NamespaceUri="http://www.opcfoundation.org/UA/units/un/cefact", UnitId=4408652, DisplayName=ua.LocalizedText("°C"), Description=ua.LocalizedText("degree Celsius"))
    await T.add_property(0, "EngineeringUnits", eu)
    await T.add_property(0, "EURange", ua.Range(Low=0.0, High=1200.0))
    await p.add_variable(ua.NodeId("DemoPlant.LineA.Sim_Furnace_01.Temperature_NoUnit", i), ua.QualifiedName("Temperature_NoUnit", i), 26.5, ua.VariantType.Double)
    kq = {"asyncua": getattr(asyncua, "__version__", "?"), "endpoint": URL, "bien": [], "cay": []}
    async with s:
        async with Client(URL) as c:
            ix = await c.get_namespace_index(NS)

            async def duyet(n, sau):
                for x in await n.get_children():
                    bn = await x.read_browse_name()
                    if sau == 0 and bn.NamespaceIndex != ix: continue
                    lop = (await x.read_node_class()).name
                    kq["cay"].append(dict(sau=sau, ten=bn.Name, lop=lop, node_id=x.nodeid.to_string()))
                    log("  " * sau + bn.Name, lop, x.nodeid.to_string())
                    await duyet(x, sau + 1)
            await duyet(c.nodes.objects, 0)
            base = [f"{ix}:DemoPlant", f"{ix}:LineA", f"{ix}:Sim_Furnace_01"]
            for ten in ("Temperature", "Temperature_NoUnit"):
                n = await c.nodes.objects.get_child(base + [f"{ix}:{ten}"])
                dt = (await c.get_node(await n.read_data_type()).read_browse_name()).Name
                dv = await n.read_data_value()
                b = dict(ten=ten, node_id=n.nodeid.to_string(), display_name=(await n.read_display_name()).Text, value=dv.Value.Value, data_type=dt, status=dv.StatusCode.name, co_source_timestamp=dv.SourceTimestamp is not None, engineering_units=None)
                for x in await n.get_properties():
                    if (await x.read_browse_name()).Name == "EngineeringUnits":
                        e = await x.read_value(); b["engineering_units"] = dict(display=e.DisplayName.Text, unit_id=e.UnitId)
                try:
                    await n.write_value(99.0); b["ghi"] = "được"
                except ua.UaStatusCodeError as e:
                    b["ghi"] = "từ chối: " + type(e).__name__
                kq["bien"].append(b); log(b)
            nhan = []

            class H:
                def datachange_notification(self, node, val, data): nhan.append(val)
            n = await c.nodes.objects.get_child(base + [f"{ix}:Temperature"])
            sub = await c.create_subscription(200, H())
            await sub.subscribe_data_change(n)
            await asyncio.sleep(1)
            await T.write_value(27.0)
            await asyncio.sleep(1.5)
            await sub.delete()
            kq["subscription_200ms_trong_2_5s"] = nhan
            log("subscription nhận", nhan)
    log.luu(kq)

asyncio.run(main())
