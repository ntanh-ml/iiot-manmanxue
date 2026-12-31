# EP04 MQTT｜實作 01：第一台裝置，把一筆溫度送上 ThingsBoard

影片 Video：即將上架 · [English below](#english)

這個資料夾給兩支影片用：

- **實作 01**（下面的步驟）：在自架的 ThingsBoard 建一台裝置，用 MQTT 送一筆溫度，看到數字更新。
- **[EP04 的練習](#ep04)**：用 `demo.py` 分清發佈、訂閱、保留訊息和遺囑訊息。

> 以 **ThingsBoard 4.4.2**（自架，Docker）和 Windows PowerShell 5.1 為例，新版畫面可能不同。裝置名稱和數值都是模擬的，只在自己電腦的 127.0.0.1 操作。
> 截圖是實際操作時的畫面；橘框標出要按的地方，灰色塊遮住帳號、連結和權杖。

## 你會做到

建一台裝置 `Sim_Furnace_01` → 用 MQTT 送一筆 `temperature_c` → 在平台上看到數字更新。

## 0. 準備

| 需要 | 確認方法 | 注意 |
|---|---|---|
| Docker Desktop | PowerShell 輸入 `docker --version`，看到版本號 | Windows 要先有 WSL 2；公司電腦可能不能安裝，請用自己的電腦 |
| ThingsBoard 免費授權金鑰 | 在 ThingsBoard 官網申請，拿到一串 license secret | 貼上時前後不要多空白 |
| 約 3 GB 可用記憶體 | 工作管理員 | 記憶體不夠，登入頁會打不開 |

## 1. 存好金鑰，啟動 ThingsBoard

金鑰只放在自己電腦的使用者環境變數，不要寫進任何檔案：

```powershell
[Environment]::SetEnvironmentVariable('TB_LICENSE_SECRET', '<你的金鑰>', 'User')
```

**關掉 PowerShell，重開一個**（舊視窗讀不到剛設定的變數），再到這個 repo 的 [`tb`](../tb/) 資料夾：

```powershell
cd tb
docker compose run --rm -e INSTALL_TB=true thingsboard   # 只有第一次需要：建立資料庫
docker compose up -d
```

**應該看到**：等一到三分鐘，瀏覽器打開 `http://127.0.0.1:8090`，出現登入頁。

![ThingsBoard 登入頁](img/01_login.png)

**如果不行**：記憶體不足；8090 埠被別的程式占用；第一次忘了跑 `INSTALL_TB=true` 那一行。

## 2. 建立帳號並登入

4.4 版安裝完沒有預設帳號，第一次要自己建立**系統管理員**。這一步沒有截圖；也可以用 [`tb/docker-compose.yml`](../tb/docker-compose.yml) 開頭註解裡的 `curl` 指令（在命令提示字元 cmd 執行），它會同時載入示範資料，EP12、EP13 的 `demo.py` 用得到。

裝置要建在租戶（tenant）底下，所以再建一個租戶和它的管理員：

1. 用系統管理員登入 → 左側 **租戶** → 右上 **新增租戶**。

   ![租戶頁面，右上角是新增租戶](img/02_tenants.png)

2. **標題** 填一個名稱（這裡用「實作示範」）→ **新增**。

   ![新增租戶](img/03_add_tenant.png)

3. 在這個租戶那一列按人像圖示（租戶管理員）→ **新增使用者** → 填電子郵件，**啟用方式** 選「顯示啟用連結」→ **新增**。

   ![新增租戶管理員，啟用方式選顯示啟用連結](img/04_add_user.png)

4. 跳出 **使用者啟用連結**：複製連結，用瀏覽器打開，設定密碼。這條連結等於帳號的鑰匙，不要傳給別人。

   ![使用者啟用連結（連結已遮住）](img/05_activation_link.png)

5. 之後都用這個租戶管理員登入。介面語言在 **個人資料 → 語言**，選「中文 (台灣)」。

   ![個人資料裡的語言設定](img/06_language.png)

6. 登入後如果跳出「認識 AI 助理」，按 **稍後再說**。本系列不用它。

   ![AI 助理介紹視窗，按稍後再說](img/07_ai_dialog.png)

## 3. 新增裝置

1. 左側 **裝置與資產 → 裝置** → 右上 **新增裝置**。清單現在是空的。

   ![裝置清單](img/08_devices_menu.png)

2. 在小選單裡再選一次 **新增裝置**。

   ![新增裝置的小選單](img/09_add_menu.png)

3. **名稱** 輸入 `Sim_Furnace_01`，其他維持預設 → **新增**。

   ![輸入裝置名稱](img/10_device_name.png)

4. 跳出「裝置已建立。讓我們檢查連線！」，先按 **關閉**。

   ![裝置已建立的視窗（指令已遮住）](img/11_created_dialog.png)

**應該看到**：清單多一行 `Sim_Furnace_01`，狀態是 **不活躍**，因為還沒收到任何資料。

![清單多了一台裝置](img/12_device_list.png)

## 4. 複製存取權杖

點那一行打開裝置 → **複製存取權杖**。

![複製存取權杖按鈕](img/13_copy_token.png)

- 權杖等於這台裝置的密碼，不要貼到公開的地方。
- 旁邊的「複製裝置識別碼」是另一串，不能用來登入 MQTT。

## 5. 用 MQTT 送一筆溫度

不用另外安裝 MQTT 工具，直接用 Docker 裡的 `mosquitto_pub`：

```powershell
$env:TB_TOKEN = '<剛才複製的權杖>'
docker run --rm eclipse-mosquitto:2.0.23 mosquitto_pub -h host.docker.internal -p 1884 -t v1/devices/me/telemetry -u $env:TB_TOKEN -m '{\"temperature_c\":851.5}'
```

| 參數 | 意思 |
|---|---|
| `-h host.docker.internal -p 1884` | 從容器連到你電腦上的 ThingsBoard（這個 repo 的 MQTT 埠是 1884） |
| `-t v1/devices/me/telemetry` | ThingsBoard 固定的遙測主題 |
| `-u $env:TB_TOKEN` | 用存取權杖當帳號，平台就知道是哪一台裝置 |
| `-m '{...}'` | 送出的 JSON：鍵 `temperature_c`，值 851.5 |

**應該看到**：指令跑完，沒有任何訊息。沒有訊息就是成功。

**常見錯誤**（實際試過的輸出）

| 終端機顯示 | 原因 |
|---|---|
| `Connection error: Connection Refused: not authorised.` | 權杖貼錯，或貼成裝置識別碼 |
| `Error: Connection refused` | 埠打錯，或 ThingsBoard 還沒啟動好 |

> Windows PowerShell 5.1 會吃掉 JSON 裡的雙引號，所以要寫成 `\"`。

## 6. 在平台上看到數字

切到 **最新遙測** 分頁。

**應該看到**：一行 `temperature_c`，值 851.5，還有更新時間。

![最新遙測：851.5](img/14_telemetry_first.png)

**如果沒有**：先看第 5 步有沒有錯誤訊息，再檢查主題是不是 `v1/devices/me/telemetry`。

## 7. 再送幾筆

把 851.5 換成 853.2、856.8、854.1、849.7、852.6，一筆一筆送。

**應該看到**：同一行的數值和時間跟著更新，不用重新整理頁面。

![最新遙測：最後一筆 852.6](img/15_telemetry_last.png)

## 補充：讓平台幫你產生指令

裝置頁的 **檢查連線 → MQTT** 會產生這台裝置專用的指令。用在這個 repo 的環境，要把埠從 1883 改成 **1884**，鍵名改成 `temperature_c`，後面幾集的實作才接得上。

![檢查連線視窗（指令已遮住）](img/16_check_connection.png)

## 用完

```powershell
cd tb
docker compose stop
```

## 沒有截圖的部分

- 第 1 步的安裝過程和第 5 步的終端機：用文字列出指令和輸出。
- 第 2 步第一次建立系統管理員的畫面：錄影時帳號已經建好，沒有拍到。
- 收到資料後裝置變成「活躍」的清單：這一集沒有拍，可以看[實作 03 的裝置清單](../i12-thiet-ke-canh-bao/README.md)。

---

<a id="ep04"></a>
## EP04 的練習（約 45 分鐘）

> 程式註解目前多為越南文。

用兩個模擬用戶端分清發佈、訂閱、保留訊息和遺囑訊息。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
docker compose up -d
python demo.py
```

結果寫在 `data/i04.json` 和 `data/i04_log.txt`。

**步驟**

1. 照命名規則訂一個資料主題和一個狀態主題。
   - 應該看到：兩個名稱分開，表上寫明各自用途。
2. 兩個用戶端訂閱同一主題，再發佈一筆模擬資料。
   - 應該看到：兩邊都收到同一則訊息和時間戳記。
3. 發佈一筆保留訊息，再開一個新的訂閱者。
   - 應該看到：新訂閱者馬上收到保留的那一筆。
4. 比較正常 DISCONNECT 和發佈端突然中斷。
   - 應該看到：記錄看得出什麼情況才送出遺囑訊息，各自量時間。
5. 每個實驗記下 QoS、Retain、Will。
   - 應該看到：一張對照表，附實際觀察到的結果。

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

---

<a id="english"></a>
# English

## Hands-on 01: your first device, one temperature into ThingsBoard

Shown with **ThingsBoard 4.4.2** (self-hosted, Docker) and Windows PowerShell 5.1. Simulated names and values, 127.0.0.1 only. The screenshots above follow the same step numbers; the UI is in Traditional Chinese.

1. **Start ThingsBoard:** put the free licence key in the user environment variable `TB_LICENSE_SECRET` (never in a file), reopen PowerShell, then in `tb/` run `docker compose run --rm -e INSTALL_TB=true thingsboard` once and `docker compose up -d`. The login page appears at `http://127.0.0.1:8090` after 1–3 minutes.
2. **Accounts:** 4.4 ships without a default account. Create the system administrator (no screenshot of this first-run step), add a tenant and a tenant administrator with *Show activation link*, set the password, and sign in as that tenant administrator.
3. **Add a device** named `Sim_Furnace_01`. It is listed as *Inactive* until data arrives.
4. **Copy access token** (not the device ID). Treat it like a password.
5. **Send one value** with the `mosquitto_pub` command above. No output means success; `not authorised` means a wrong token, `Connection refused` means a wrong port or a server that is not ready.
6. **Latest telemetry** shows `temperature_c` 851.5; send more values and the row updates live.

## EP04 exercise (about 45 minutes)

> Code comments are mostly in Vietnamese for now.

Use two simulated clients to tell publish, subscribe, retained and Will messages apart.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i04.json` and `data/i04_log.txt`.

**Steps**

1. Name one data topic and one status topic.
   - Expected: Two separate names with their purpose recorded.
2. Subscribe two clients to one topic and publish one sample.
   - Expected: Both receive the same message and timestamp.
3. Publish a retained message, then start a new subscriber.
   - Expected: The new subscriber receives the retained message at once.
4. Compare a clean DISCONNECT with an abrupt publisher stop.
   - Expected: The log shows when the Will message is delivered, timed per case.
5. Record QoS, Retain and Will for every test.
   - Expected: A comparison table with observed results.

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
