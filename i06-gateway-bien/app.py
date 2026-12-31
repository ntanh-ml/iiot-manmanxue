"""i06: hai nguồn giả trong mạng Docker nội bộ (không mở cổng ra ngoài).
plc  = Sim_PLC_01, Modbus TCP cổng 5020, holding register 0 = nhiệt độ x10 (số nguyên, 850,3 °C -> 8503).
lo   = Sim_Furnace_01, OPC UA opc.tcp://lo:4840/demo/, biến Temperature (Double, °C, có EngineeringUnits).
Giá trị đổi mỗi 1 s theo seed cố định. Mỗi lần đổi in một dòng "GT" (ts ms, giá trị) để so với số gateway gửi lên.
"""
import asyncio, json, math, random, sys, time


def chuoi(seed, goc, bien_do):
    r = random.Random(seed); k = 0
    while True:
        yield round(goc + bien_do * math.sin(2 * math.pi * k / 120) + r.gauss(0, 0.3), 1); k += 1


def plc():
    from pymodbus.server import ModbusTcpServer
    from pymodbus.simulator import DataType, SimData, SimDevice
    st = {"raw": 8500}
    async def hd(fc, start, addr, count, regs, values): regs[0] = st["raw"]
    async def chay():
        s = ModbusTcpServer(SimDevice(id=1, simdata=[SimData(address=0, values=[0, 0], datatype=DataType.REGISTERS)], action=hd), address=("0.0.0.0", 5020))
        asyncio.create_task(s.serve_forever())
        for v in chuoi(606, 850.0, 3.0):
            st["raw"] = int(round(v * 10)); print("GT", json.dumps({"dev": "Sim_PLC_01", "ts": int(time.time() * 1000), "raw": st["raw"]}), flush=True)
            await asyncio.sleep(1 - time.time() % 1)
    asyncio.run(chay())


def lo():
    from asyncua import Server, ua
    async def chay():
        s = Server(); await s.init()
        s.set_endpoint("opc.tcp://0.0.0.0:4840/demo/"); s.set_server_name("Demo IIoT i06 (lab)")
        s.set_security_policy([ua.SecurityPolicyType.NoSecurity])
        i = await s.register_namespace("urn:demo:iiot")
        o = await s.nodes.objects.add_object(ua.NodeId("Sim_Furnace_01", i), ua.QualifiedName("Sim_Furnace_01", i))
        T = await o.add_variable(ua.NodeId("Sim_Furnace_01.Temperature", i), ua.QualifiedName("Temperature", i), 846.0, ua.VariantType.Double)
        eu = ua.EUInformation(NamespaceUri="http://www.opcfoundation.org/UA/units/un/cefact", UnitId=4408652, DisplayName=ua.LocalizedText("°C"), Description=ua.LocalizedText("degree Celsius"))
        await T.add_property(0, "EngineeringUnits", eu)
        async with s:
            await asyncio.sleep(0.5 - time.time() % 1 if time.time() % 1 < 0.5 else 1.5 - time.time() % 1)  # lệch nửa giây so với PLC
            for v in chuoi(607, 846.0, 2.0):
                await T.write_value(v); print("GT", json.dumps({"dev": "Sim_Furnace_01", "ts": int(time.time() * 1000), "v": v}), flush=True)
                await asyncio.sleep(1 - (time.time() - 0.5) % 1)
    asyncio.run(chay())


{"plc": plc, "lo": lo}[sys.argv[1]]()
