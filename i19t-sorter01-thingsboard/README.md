# 實作 05：分揀線 → ThingsBoard（儀表板與緊急停止警報）｜Hands-on 05: Sorting Line to ThingsBoard

影片 Video：即將上架 · [English below](#english)

> 以 **ThingsBoard 4.4.2**（自架，Docker）和 Windows PowerShell 5.1 為例，新版畫面可能不同。裝置名稱、數值與分揀線狀態都是模擬的，只在自己電腦的 `127.0.0.1` 操作。
> 截圖是實際操作時的畫面，橘框標出要按的地方。

## 你會做到

建一台模擬分揀線裝置 `Sim_Sorter_01` → 用本資料夾的 [`sorter_sim.py`](sorter_sim.py) 透過 MQTT 每秒送 **9 個遙測欄位** → 做一張總覽 `Sorter Overview` → 設定 **緊急停止警報**（`machine_state` 等於 `ESTOP` 就建立，回到 `RUN` 就清除），再實際觸發和復歸。

## 0. 準備

1. 先做完[實作 01](../i04-mqtt/README.md)：ThingsBoard 已啟動，網頁在 `http://127.0.0.1:8090`，MQTT 埠是 `1884`。
2. Python 3.12 以上，安裝 `paho-mqtt`：

```powershell
pip install paho-mqtt==2.2.0
```

3. 登入後如果跳出「認識 AI 助理」，按 **稍後再說**。

## 1. 一包資料長什麼樣

先試跑，不用連 ThingsBoard：

```powershell
python sorter_sim.py --dry-run --seconds 5
```

**應該看到**：每秒一行 JSON，九個欄位。

| 欄位名稱 | 型別 | 單位／值域 | 說明 |
|---|---|---|---|
| `belt_speed_mps` | float | m/s（0 或 0.10–0.40） | 輸送帶速度（預設 0.25） |
| `motor_rpm` | int | rpm | 馬達轉速（0.25 m/s 時約 955） |
| `vfd_hz` | float | Hz | 變頻器頻率（0.25 m/s 時約 32.9） |
| `encoder_count` | int | 脈波數 | 滾筒軸編碼器累計脈波（1000 ppr） |
| `count_a` | int | 箱 | A 道（矮箱）累計計數 |
| `count_b` | int | 箱 | B 道（高箱）累計計數 |
| `count_reject` | int | 箱 | 剔除道（紅標）累計計數 |
| `fifo_len` | int | 箱 | 目前在檢測門與推桿之間的箱子數 |
| `machine_state` | string | `RUN` / `PAUSE` / `ESTOP` | 機台狀態（`ESTOP` 沒有連字號） |

這包資料沒有自己帶時間，ThingsBoard 會用收到的時間記下來。

## 2. 新增裝置，複製存取權杖

1. 左側 **裝置設定檔** → **新增裝置設定檔** → 名稱 `Sim_Sorter`。警報規則會寫在這裡。（這一步沒有截圖）
2. **裝置與資產 → 裝置 → 新增裝置**：名稱 `Sim_Sorter_01`，裝置設定檔選 `Sim_Sorter` → **新增**。跳出檢查連線的視窗，先關閉。

   ![新增 Sim_Sorter_01](img/01_add_device.png)

   **應該看到**：清單多一台，狀態 **不活躍**，因為還沒收到資料。

   ![裝置清單](img/02_device_list.png)

3. 打開它 → **複製存取權杖**（不是「複製裝置識別碼」）。

   ![複製存取權杖](img/03_copy_token.png)

## 3. 啟動模擬程式

權杖只放環境變數，不要寫進任何檔案：

```powershell
$env:TB_SORTER_TOKEN = '<剛才複製的存取權杖>'
python sorter_sim.py
```

**應該看到**：終端機顯示 `已連上 MQTT 127.0.0.1:1884`，接著每秒一行 JSON；切到 **最新遙測**，九個欄位都在，數字持續更新。

![最新遙測的九個欄位](img/04_telemetry_nine_keys.png)

**常見錯誤**（實際試過的輸出）

| 終端機顯示 | 原因 |
|---|---|
| `MQTT 連線被拒（Not authorized…）` | 權杖貼錯，或貼成裝置識別碼 |
| `連不到 127.0.0.1:1999（…Connection refused…）` | 埠打錯（應該是 1884），或 ThingsBoard 還沒啟動好 |

如果顯示 `缺少環境變數 TB_SORTER_TOKEN`，就是忘了在同一個 PowerShell 視窗先設定權杖。

## 4. 建立儀表板 `Sorter Overview`

1. **監控 → 儀表板 → 新增儀表板**，標題 `Sorter Overview` → **新增**。會直接進入編輯模式。

   ![建立 Sorter Overview](img/05_new_dashboard.png)

2. **別名 → 新增別名**：`Sorter 01`，**單一實體 → 裝置 → `Sim_Sorter_01`** → **新增 → 儲存**。

   ![別名 Sorter 01](img/06_alias.png)

3. **新增小工具 → 所有小工具 → Value card**：實體別名 `Sorter 01`，資料鍵 `belt_speed_mps`，標籤「輸送帶速度」。**單位預設是 `°C`，要改成 `m/s`**，小數位數改成 2。

   ![速度的數值卡（單位還沒改）](img/07_speed_card.png)

4. 再加一張 **Value card**：資料鍵 `machine_state`，標籤「機台狀態」，把單位清空。
5. 加一張 **Time series chart**：用 **新增系列** 放 `count_a`、`count_b`、`count_reject`。

   ![三個計數放進同一張圖](img/08_chart_three_keys.png)

6. 加一張 **Alarms table**，實體別名一樣選 `Sorter 01` → **新增**，最後按 **儲存**。

   ![新增警報表](img/09_alarms_table.png)

**應該看到**：速度 0.25 m/s、狀態 RUN、三條往上累加的線，警報表是空的。下圖已經調過小工具的位置、大小和標籤，時間範圍是最近 5 分鐘。

![運轉中的 Sorter Overview](img/10_dashboard_run.png)

計數會一直往上加，看斜率就能看出各道大概的出貨速度。

## 5. 設定緊急停止警報

1. **裝置設定檔** → 打開 `Sim_Sorter` → **警報規則** 分頁 → **＋** → 建立新警報規則。

   ![警報規則分頁](img/11_alarm_rules_tab.png)

2. **警報類型** 填「緊急停止」。**新增參數**：目前實體、最新遙測、鍵 `machine_state`、參數名稱 `state`。

   ![參數 state 對應 machine_state](img/12_parameter.png)

3. **新增觸發條件**：嚴重程度 **重要** → **新增條件 → 新增參數篩選器**：`state`，值型別 **字串**，操作選 **等於**，值 `ESTOP` → **新增 → 儲存**。

   ![觸發條件：state 等於 ESTOP](img/13_condition_estop.png)

4. **新增清除條件**：一樣的做法，值改成 `RUN`。
5. 存檔前確認兩個條件都對，再按 **新增**。

   ![觸發和清除條件](img/14_rule_overview.png)

**應該看到**：清單多一條「緊急停止」，清除條件有打勾。

![警報規則已存好](img/15_rule_saved.png)

## 6. 觸發緊急停止，再復歸

在跑 `sorter_sim.py` 的視窗輸入：

```text
estop
```

**應該看到**：速度變 0 m/s，狀態變 `ESTOP`，警報表出現一筆「緊急停止」，狀態是「未清除、未確認」。這一次實測，大約 3 秒後畫面上就看得到。

![緊急停止後的總覽](img/16_estop_alarm.png)

再輸入：

```text
reset
```

**應該看到**：狀態回到 `RUN`，輸送帶恢復 0.25 m/s，警報自動變成「已清除、未確認」。清除是規則做的，確認要有人按。

![復歸後，警報已清除](img/17_reset_cleared.png)

其他可用指令：`pause`、`run`、`speed 0.35`、`q`（結束）。

> 換成真正的 PLC 時，可以用[實作 02 的 IoT Gateway](../i06-gateway-bien/README.md) 讀暫存器。只要欄位名稱、單位和狀態格式一致，儀表板和警報規則就能沿用。

## 警報沒出現，照這個順序查

1. **最新遙測**：`machine_state` 有沒有變成 `ESTOP`？
2. **裝置**：`Sim_Sorter_01` 用的設定檔是不是 `Sim_Sorter`？
3. **警報規則**：值有沒有多打連字號（`E-STOP`），值型別是不是「字串」？

## 沒有截圖的部分

終端機（用文字列出指令和輸出）、建立裝置設定檔 `Sim_Sorter`、機台狀態那張數值卡的設定。

只在自己電腦上的隔離實驗環境執行；不要未經核准把生產設備接上企業網路或網際網路。

---

<a id="english"></a>
## English — Hands-on 05: Sorting Line Telemetry & E-STOP Alarm on ThingsBoard

Shown with **ThingsBoard 4.4.2** (self-hosted via Docker) and Windows PowerShell 5.1; newer versions may look different. All device names and data are simulated, `127.0.0.1` only. `sorter_sim.py` is a lightweight 1D numerical simulator (no 3D rendering code). The screenshots above follow the same step numbers; the UI is in Traditional Chinese.

0. **Prerequisites:** finish [Hands-on 01](../i04-mqtt/README.md) (ThingsBoard at `http://127.0.0.1:8090`, MQTT port `1884`) and install `paho-mqtt==2.2.0`.
1. **Test offline:** `python sorter_sim.py --dry-run --seconds 5` prints the 9 telemetry keys. No `ts` field is sent, so ThingsBoard records the server receive time.
2. **Create** device profile `Sim_Sorter` and device `Sim_Sorter_01` with that profile; copy its access token.
3. **Run:** `$env:TB_SORTER_TOKEN = '<token>'` (never save tokens in files), then `python sorter_sim.py`. All 9 keys update under *Latest telemetry*.
4. **Dashboard `Sorter Overview`:** *Value card* for `belt_speed_mps` (change the default unit °C to m/s), *Value card* for `machine_state`, *Time series chart* for the three counters, and an *Alarms table*.
5. **Alarm rule** on the profile: string `machine_state` equals `ESTOP` (no hyphen) triggers; equals `RUN` clears.
6. **Trigger & reset:** type `estop` in the simulator window; the alarm showed up on the dashboard after about 3 seconds in the recorded run. Type `reset` and it becomes *cleared, unacknowledged*.

Run only in an isolated lab on your own computer. All data and device names are simulated.
