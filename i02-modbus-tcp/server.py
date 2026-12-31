"""Máy chủ Modbus TCP giả lập (PyModbus), CHỈ 127.0.0.1:5020. Holding register offset 0 = 265; offset 1–19 = 1…19. Ctrl+C để dừng."""
import asyncio
from pymodbus.server import StartAsyncTcpServer
from pymodbus.simulator import DataType, SimData, SimDevice

TB = SimDevice(id=1, simdata=[SimData(address=0, values=[265] + list(range(1, 20)), datatype=DataType.REGISTERS)])
if __name__ == "__main__":
    asyncio.run(StartAsyncTcpServer(TB, address=("127.0.0.1", 5020)))
