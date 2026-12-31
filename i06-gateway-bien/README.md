# EP06 邊緣閘道器｜實作 02：Modbus 和 OPC UA，一步一步接上 ThingsBoard

影片 Video：即將上架 · [English below](#english)

這個資料夾給兩支影片用：

- **實作 02**（下面的步驟）：用 ThingsBoard IoT Gateway，把兩個模擬來源接進平台。
- **[EP06 的練習](#ep06)**：`demo.py` 自動版，用 Mosquitto 代替 ThingsBoard 收資料。

> 以 **ThingsBoard 4.4.2**（自架，Docker）為例；平台下載的 Compose 檔用 `thingsboard/tb-gateway:3.8-stable`，畫面上顯示的閘道器版本是 **3.8.5**。新版畫面可能不同。
> 裝置名稱和數值都是模擬的，只在自己電腦的 127.0.0.1 和 Docker 內部網路操作。截圖是實際操作時的畫面；橘框標出要按的地方，灰色塊遮住啟動指令。

## 你會做到

兩個模擬來源（Modbus TCP 的模擬 PLC、OPC UA 模擬伺服器）→ 一台閘道器 `Sim_Gateway_01` → ThingsBoard 上出現 `Sim_PLC_01` 和 `Sim_OPCUA_01`，都送 `temperature_c`。

## 0. 準備

先做完[實作 01](../i04-mqtt/README.md)：ThingsBoard 已啟動，能用租戶管理員登入 `http://127.0.0.1:8090`。沒啟動就到 `tb` 資料夾執行 `docker compose up -d`。

## 1. 啟動兩個模擬來源

在這個資料夾執行：

```powershell
docker compose -f docker-compose.thuc_hanh.yml up -d --build plc lo
docker ps
```

| 服務 | 是什麼 | 在 Docker 網路裡的位址 |
|---|---|---|
| `plc` | 模擬 PLC，Modbus TCP | `plc:5020`，保持暫存器位址 0 = 溫度 × 10 |
| `lo` | OPC UA 模擬伺服器 | `opc.tcp://lo:4840/demo/`，`Sim_Furnace_01` 底下的 `Temperature` |

**應該看到**：`docker ps` 裡 `iiot_th02-plc-1` 和 `iiot_th02-lo-1` 都是 `Up`。

**如果不行**：Docker Desktop 沒開；或找不到網路 `iiot_tb_default`，代表 `tb` 的 ThingsBoard 還沒啟動過，先啟動它。

## 2. 在 ThingsBoard 建立閘道器

1. 左側 **裝置與資產 → Gateway** → 右上 **Add Gateway**。

   ![Gateway 清單](img/01_gateway_page.png)

2. **Name** 填 `Sim_Gateway_01`，**裝置設定檔** 選 `default` → **Create**。

   ![建立閘道器](img/02_add_gateway.png)

**應該看到**：先跳出「啟動命令」視窗；關掉後，閘道器頁面的狀態是 **Inactive**，還沒連上。

![閘道器還沒連上](img/03_not_connected.png)

## 3. 啟動閘道器

1. 按 **啟動命令** → **下載**，拿到平台準備好的 `docker-compose.yml`。放進一個新的空資料夾。

   ![啟動命令視窗，下載 docker-compose.yml](img/04_launch_command.png)

   檔案裡已經有這台閘道器的權杖，等於它的通行證：不要貼到公開的地方，也不要提交到 Git。

2. 打開檔案，改一行。閘道器跑在容器裡，要用 Docker 網路裡找得到的名稱：

   ```yaml
   # 原本 TB_GW_HOST=host.docker.internal，改成：
   - TB_GW_HOST=thingsboard
   # TB_GW_PORT=1883 不用改（1884 是給你電腦用的埠）
   ```

3. 同一個資料夾新增 `docker-compose.override.yml`，讓閘道器加入 ThingsBoard 的網路：

   ```yaml
   services:
     tb-gateway:
       networks: [tb]
   networks:
     tb: {external: true, name: iiot_tb_default}
   ```

4. 在這個資料夾啟動：

   ```powershell
   docker compose up -d
   ```

   如果出現 `version` 已過時（obsolete）的警告，不影響執行。

**應該看到**：回到 Gateway 清單，狀態變成 **Active**，版本 3.8.5。

![閘道器已連上](img/05_gateway_active.png)

**一直沒連上**：先看 `TB_GW_HOST`。容器裡的 `127.0.0.1` 指的是容器自己，不是你的電腦。

## 4. 新增 Modbus 連接器

1. 點開 `Sim_Gateway_01` → **Connectors configuration**。

   ![Connectors configuration 按鈕](img/06_connectors_button.png)

2. **Add connector**：**Type** 選 `MODBUS`，**Name** 填 `Modbus PLC` → **新增**。

   ![新增 Modbus 連接器](img/07_connector_add.png)

3. 點清單裡的 `Modbus PLC` → 右上切到 **Advanced** → **Configuration\*** 分頁。一開始是預設內容（主機 `127.0.0.1`、埠 5021），要整份換掉。

   ![Modbus 的預設設定](img/08_modbus_defaults.png)

4. 貼上本資料夾 [`gw/modbus.json`](gw/modbus.json) 的內容。檔案最後的 `"id"` 那一行不用貼（記得也拿掉它前面的逗號）→ **儲存**。

   ![貼上設定後的 Modbus 連接器](img/09_modbus_config.png)

   | 欄位 | 值 | 說明 |
   |---|---|---|
   | `host` / `port` | `plc` / `5020` | 填容器名稱，不填 127.0.0.1 |
   | `unitId` | `1` | 站號 |
   | `deviceName` | `Sim_PLC_01` | 平台用這個名稱建立裝置 |
   | `tag` | `temperature_c` | 遙測鍵名，單位寫在名稱裡 |
   | `functionCode` | `3` | 讀保持暫存器 |
   | `address` | `0` | 手冊常寫 40001；這裡從 0 算起 |
   | `divider` | `10` | 暫存器存的是溫度 × 10 |
   | `waitAfterFailedAttemptsMs` | `5000` | 連不上時等 5 秒再試；介面的預設是 300000（300 秒） |

   另一筆 `temperature_raw` 是沒有除以 10 的原始值，方便對照。

5. 切回 **Basic → Master Connections** 檢查。

   ![Basic 模式下的 Modbus 來源](img/10_modbus_master.png)

**應該看到**：**裝置** 清單自動出現 `Sim_PLC_01`，狀態 **活躍**。

![裝置清單出現 Sim_PLC_01](img/11_first_device.png)

## 5. 新增 OPC UA 連接器

1. 回到連接器頁，按 **＋**：**Type** 選 `OPCUA`，**Name** 填 `OPC UA lo` → **新增**。

   ![新增 OPC UA 連接器](img/12_opcua_add.png)

2. 一樣到 **Advanced → Configuration\***，貼上 [`gw/opcua.json`](gw/opcua.json) 的內容（最後的 `"id"` 不用貼），再把 `deviceNameExpression` 改成 `Sim_OPCUA_01` → **儲存**。

   ![貼上設定後的 OPC UA 連接器](img/13_opcua_config.png)

   | 欄位 | 值 | 說明 |
   |---|---|---|
   | `url` | `opc.tcp://lo:4840/demo/` | 結尾的 `/demo/` 不要漏掉 |
   | `security` / `identity` | `None` / `anonymous` | 只適合自己電腦上的實驗環境 |
   | `deviceNodePattern` | `Root\\.Objects\\.Sim_Furnace_01` | 節點路徑，名稱和層級拼錯就讀不到 |
   | `deviceNameExpression` | `Sim_OPCUA_01` | 平台上的裝置名稱（檔案裡原本是 EP06 用的 `Sim_Furnace_01`） |
   | `key` ← `value` | `temperature_c` ← `${Temperature}` | |

3. 切回 **Basic → Server\*** 檢查網址。

   ![Basic 模式下的 OPC UA 伺服器設定](img/14_opcua_server.png)

**應該看到**：裝置清單出現第二台 `Sim_OPCUA_01`。兩台的鍵名相同，但裝置名稱不同，平台不會混在一起。

![兩台裝置都活躍](img/15_two_devices.png)

## 6. 檢查數字對不對

分別打開兩台裝置的 **最新遙測**：

![Sim_PLC_01 的最新遙測：850.8 和原始值 8508](img/16_telemetry_plc.png)

![Sim_OPCUA_01 的最新遙測：845.5](img/17_telemetry_opcua.png)

**應該看到**：`Sim_PLC_01` 的 `temperature_c` 是 `temperature_raw` 除以 10。如果 `temperature_c` 也是好幾千，就是 `divider` 沒設好。

再拿來源自己的記錄對一次：

```powershell
docker logs --tail 5 iiot_th02-plc-1
docker logs --tail 5 iiot_th02-lo-1
```

來源每秒換一個值，所以要比對同一個時間的那一筆。

## 7. 停掉一路試試看

```powershell
docker stop iiot_th02-plc-1
```

**應該看到**

- 連接器頁：`Modbus PLC` 的狀態變紅點，`OPC UA lo` 還是正常。

  ![Modbus 連接器變成紅點](img/18_connector_error.png)

- `Sim_PLC_01` 的時間停住（這次停在 16:01:30），`Sim_OPCUA_01` 照常更新（16:03:06）。一邊斷了，另一邊還能照常送。

  ![Sim_PLC_01 停在 16:01:30](img/19_plc_frozen.png)

  ![Sim_OPCUA_01 繼續更新](img/20_opcua_running.png)

再開回來：

```powershell
docker start iiot_th02-plc-1
```

**應該看到**：連接器重新連上後，數字又開始動。

![Sim_PLC_01 恢復更新](img/21_plc_recovered.png)

要等多久看連接器的重試設定：本資料夾的 `modbus.json` 是 5 秒，介面的預設是 300 秒。

> 這個練習只讀取和上傳遙測，沒有從平台寫值回設備。

## 資料沒上來，照這個順序查

1. **閘道器**：清單裡是不是 Active？
2. **連接器**：位址、換算、裝置名稱三件事對不對？狀態是不是紅點？
3. **最新遙測**：鍵名是不是 `temperature_c`？

## 用完

```powershell
docker compose down -v                                    # 在閘道器的資料夾
docker compose -f docker-compose.thuc_hanh.yml down       # 在這個資料夾
```

## 沒有截圖的部分

第 1、3、6、7 步的終端機和文字檔修改：用文字列出指令和內容，沒有截圖。

---

<a id="ep06"></a>
## EP06 的練習（約 55 分鐘）

> 這個練習的 `gw/opcua.json` 裝置名稱是 `Sim_Furnace_01`，和實作 02 的 `Sim_OPCUA_01` 不同。程式註解目前多為越南文。

把兩個不同協定的模擬來源接進同一個平台，設備身分和單位都不跑掉。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
python demo.py   # 會自動用 docker compose 啟動 PLC、OPC UA 模擬、閘道器和 Mosquitto（代替 ThingsBoard 收資料，不用啟動 ../tb）
```

結果寫在 `data/i06.json` 和 `data/i06_log.txt`。

**步驟**

1. 為兩個來源建對應表，溫度單位寫清楚。
   - 應該看到：兩個不同的設備 ID，來源／目的欄和單位都清楚。
2. 啟動實驗環境，接上讀 Modbus 的 connector。
   - 應該看到：記錄看到讀暫存器和對應後的遙測鍵名。
3. 加上 OPC UA connector，對應 Temperature 變數。
   - 應該看到：上平台前就看到正確的節點。
4. 在閘道器送出的 MQTT 訊息裡檢查兩台設備。
   - 應該看到：遙測保持正確的設備名稱、型別和單位。
5. 停掉一個模擬來源，比較兩邊資料的新舊。
   - 應該看到：分得出「最後一筆」和「還在更新」。

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

---

<a id="english"></a>
# English

## Hands-on 02: Modbus and OPC UA into ThingsBoard through IoT Gateway

Shown with **ThingsBoard 4.4.2** and gateway image `thingsboard/tb-gateway:3.8-stable` (reported version 3.8.5). Simulated names and values; 127.0.0.1 and internal Docker networks only. The screenshots above follow the same step numbers.

1. **Start the sources** in this folder: `docker compose -f docker-compose.thuc_hanh.yml up -d --build plc lo` (needs the `iiot_tb_default` network created by `tb/`).
2. **Create the gateway** `Sim_Gateway_01` (*Devices & assets → Gateway → Add Gateway*, profile `default`).
3. **Run it:** download `docker-compose.yml` from *Launch command*, change `TB_GW_HOST` to `thingsboard`, add the `docker-compose.override.yml` shown above, `docker compose up -d`. Expected: *Active*. The downloaded file contains the gateway token; keep it private.
4. **Modbus connector** `Modbus PLC`: *Advanced → Configuration*, paste `gw/modbus.json` without the trailing `id`. `Sim_PLC_01` appears in *Devices*. Address 0 is what manuals often call 40001; `divider` 10 because the register holds temperature × 10.
5. **OPC UA connector** `OPC UA lo`: paste `gw/opcua.json` without `id` and set `deviceNameExpression` to `Sim_OPCUA_01`.
6. **Check** *Latest telemetry* on both devices and compare with `docker logs`.
7. **Stop `iiot_th02-plc-1`:** the Modbus connector turns red and `Sim_PLC_01` freezes while `Sim_OPCUA_01` keeps updating; after `docker start` it recovers (retry wait 5 s in this file, 300 s by default in the UI).

Read-only exercise: nothing is written back to the devices.

## EP06 exercise (about 55 minutes)

> Here `gw/opcua.json` keeps the device name `Sim_Furnace_01`; Hands-on 02 uses `Sim_OPCUA_01`. Code comments are mostly in Vietnamese for now.

Bring two simulated sources with different protocols into one platform while keeping device identity and units.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i06.json` and `data/i06_log.txt`.

**Steps**

1. Build a mapping table for both sources, with temperature units.
   - Expected: Two device IDs, clear source/target columns and units.
2. Start the lab and attach the Modbus connector.
   - Expected: The log shows register reads and mapped telemetry keys.
3. Add the OPC UA connector and map the Temperature variable.
   - Expected: The right node is visible before it reaches the platform.
4. Check both devices in the MQTT messages sent by the gateway (Mosquitto stands in for ThingsBoard).
   - Expected: Telemetry keeps the right device names, types and units.
5. Stop one simulated source and compare sample age.
   - Expected: You can tell the last value apart from a live one.

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
