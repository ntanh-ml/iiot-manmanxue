# 工業物聯網圖解 🐌 IIoT step by step

YouTube 頻道 **[ML 慢慢學](https://www.youtube.com/@ml-step-by-step)** 「工業物聯網圖解」系列的練習程式：從 PLC 的一個暫存器出發，一步一步把資料送到閘道器、資料庫、看板，最後接上機器學習。每一集一個資料夾，看完影片可以照著自己做一遍；五集「實作」跟在對應的圖解集後面，前四集和對應的圖解集共用資料夾。

Hands-on exercises for the **IIoT step by step** series (Traditional Chinese) on the YouTube channel ML 慢慢學: from one PLC register to gateways, databases, dashboards and machine learning. One folder per episode; five 實作 (hands-on) episodes follow the matching episodes, and the first four share their folders.

> **模擬資料，不是工廠數據。程式與文件大部分由 AI 程式助理撰寫。** **Simulated data, not plant data. Most of the code and documentation was written by AI coding assistants.**

![自己架的 ThingsBoard 看板：模擬分揀線按下緊急停止後出現警報](i19t-sorter01-thingsboard/img/16_estop_alarm.png)

*實作 05：自己架的 ThingsBoard，資料來自模擬的分揀線。Hands-on 05: a self-hosted ThingsBoard showing a simulated sorting line.*

## 👉 先看這裡 Start here

只有 5 分鐘的話，看這三集。都是模擬資料，各跑一次：

1. [EP08 斷線補傳](i08-gui-bu-mat-mang/)：斷線 10 分鐘再補傳，1,680 筆全部到齊；故意弄丟一次確認而重送的 20 筆，也沒有重複寫入。只需要 Python。
2. [EP18 完整資料管線與故障演練](i18-ghep-duong-du-lieu/)：從模擬 PLC 一路接到看板和歷史資料庫，再故意製造斷線、時鐘偏移和塞車三種故障。塞車那次，6,601 筆沒有遺失，但最久的一筆排隊約 274 秒才處理到，README 寫明是哪一段太慢。需要 Docker 和 ThingsBoard。
3. [EP19 設備綜合效率（OEE）](i19-oee/)：一個模擬班次的 OEE 是 75.00%。計數器歸零沒處理會算成 36.22%，標準週期設錯會算成 100.00%。只需要 Python，幾秒就跑完。

If you have five minutes, look at these three. Simulated data, one run each. [EP08](i08-gui-bu-mat-mang/) cuts the uplink for 10 minutes and then forwards the backlog: all 1,680 records arrive, and 20 records resent after a deliberately lost acknowledgement are not stored twice (Python only). [EP18](i18-ghep-duong-du-lieu/) connects a simulated PLC to a dashboard and a history database, then breaks it on purpose: a cut link, a skewed clock and a message flood. In the flood none of the 6,601 messages were lost, but the slowest waited about 274 s in the queue, and the README says which step was the bottleneck (needs Docker and ThingsBoard). [EP19](i19-oee/) computes the OEE of one simulated shift: 75.00%. An unhandled counter reset turns it into 36.22%, and a wrong ideal cycle time into 100.00% (Python only, takes seconds).

資料夾用越南文命名（作者的母語），意思就是下表的主題，例如 `gui-bu-mat-mang` ＝ 斷線補傳。Folder names are in Vietnamese, the author's first language; each one matches the topic in the table, for example `gui-bu-mat-mang` = store and forward.

## 📺 影片列表 Episodes

| # | 主題 Topic | 影片 Video | 練習 Exercise |
|---|---|---|---|
| EP01 | OT 與 IT OT and IT | 即將上架 | [i01-ot-va-it](i01-ot-va-it/) |
| EP02 | Modbus TCP 讀寫暫存器 Reading registers over Modbus TCP | 即將上架 | [i02-modbus-tcp](i02-modbus-tcp/) |
| EP03 | OPC UA 資訊模型 OPC UA information model | 即將上架 | [i03-opc-ua](i03-opc-ua/) |
| EP04 | MQTT 發布／訂閱 MQTT publish/subscribe | 即將上架 | [i04-mqtt](i04-mqtt/) |
| 實作 01 | ThingsBoard：第一台裝置，送上一筆溫度 ThingsBoard hands-on: first device and first reading | 即將上架 | [i04-mqtt](i04-mqtt/) |
| EP05 | 輪詢和推送 Polling vs. push | 即將上架 | [i05-polling-hay-push](i05-polling-hay-push/) |
| EP06 | 邊緣閘道器 Edge gateway | 即將上架 | [i06-gateway-bien](i06-gateway-bien/) |
| 實作 02 | IoT Gateway：Modbus 和 OPC UA 接進 ThingsBoard IoT Gateway hands-on: Modbus and OPC UA | 即將上架 | [i06-gateway-bien](i06-gateway-bien/) |
| EP07 | JSON、時間戳記與單位 JSON, timestamps and units | 即將上架 | [i07-json-va-thoi-gian](i07-json-va-thoi-gian/) |
| EP08 | 斷線補傳 Store and forward | 即將上架 | [i08-gui-bu-mat-mang](i08-gui-bu-mat-mang/) |
| EP09 | 邊緣前處理：死區 Edge pre-processing: deadband | 即將上架 | [i09-loc-va-vung-chet](i09-loc-va-vung-chet/) |
| EP10 | 時序資料庫 Time-series database | 即將上架 | [i10-co-so-du-lieu-thoi-gian](i10-co-so-du-lieu-thoi-gian/) |
| EP11 | 工業儀表板設計 Industrial dashboard design | 即將上架 | [i11-thiet-ke-dashboard](i11-thiet-ke-dashboard/) |
| EP12 | 告警設計 Alarm design | 即將上架 | [i12-thiet-ke-canh-bao](i12-thiet-ke-canh-bao/) |
| 實作 03 | ThingsBoard 儀表板與警報 ThingsBoard hands-on: dashboard and alarms | 即將上架 | [i12-thiet-ke-canh-bao](i12-thiet-ke-canh-bao/) |
| EP13 | 資產模型與 UNS Asset model and UNS | 即將上架 | [i13-tai-san-va-uns](i13-tai-san-va-uns/) |
| 實作 04 | ThingsBoard 資產樹 ThingsBoard hands-on: asset tree | 即將上架 | [i13-tai-san-va-uns](i13-tai-san-va-uns/) |
| EP14 | OT 資安：網路分區 OT security: network zones | 即將上架 | [i14-phan-vung-mang-ot](i14-phan-vung-mang-ot/) |
| EP15 | OT 資安：憑證、加密和最小權限 OT security: certificates, encryption, least privilege | 即將上架 | [i15-chung-chi-va-quyen](i15-chung-chi-va-quyen/) |
| EP16 | Docker Compose 重建 IIoT 環境 Rebuilding the IIoT lab with Docker Compose | 即將上架 | [i16-docker-compose-iiot](i16-docker-compose-iiot/) |
| EP17 | 機器學習推論接上看板 Serving ML predictions to the dashboard | 即將上架 | [i17-duong-suy-luan-ml](i17-duong-suy-luan-ml/) |
| EP18 | 完整資料管線與故障演練 End-to-end pipeline and failure drills | 即將上架 | [i18-ghep-duong-du-lieu](i18-ghep-duong-du-lieu/) |
| EP19 | 設備綜合效率（OEE） Overall equipment effectiveness (OEE) | 即將上架 | [i19-oee](i19-oee/) |
| 實作 05 | Sorter01 分揀線接上 ThingsBoard Sorter01 hands-on: a sorting line on ThingsBoard | 即將上架 | [i19t-sorter01-thingsboard](i19t-sorter01-thingsboard/) |

影片還沒公開，程式先放在這裡。The videos are not public yet; the code is here first.

**哪些重跑過 What has been re-run**

- 2026-12-24 在全新的資料夾照 README 重跑：EP01、EP02、EP03、EP07、EP08、EP09、EP19（只需要 Python）。
- 其他集需要 Docker 或 ThingsBoard，README 裡的結果表來自 2026 年 12 月製作影片時的執行。
- 2026-12-25 在 Docker 和 ThingsBoard 4.4.2 上重跑：EP11–EP14、EP16–EP18。實作 03 的 870 °C／860 °C 警報規則也用 API 補跑過，結果寫在該集 README。

- Re-run on 2026-12-24 in a fresh folder, following the READMEs: EP01, EP02, EP03, EP07, EP08, EP09 and EP19 (Python only).
- The other episodes need Docker or ThingsBoard; the result tables in their READMEs come from the runs made for the videos in December 2026.
- Re-run on 2026-12-25 on Docker and ThingsBoard 4.4.2: EP11–EP14 and EP16–EP18. The 870 °C / 860 °C alarm rule in hands-on 03 was also run, created through the API; see its README.

## ▶️ 準備 Setup

1. Python 3.12 以上：`python -m venv .venv`，啟用後 `pip install -r requirements.txt`
2. 用到 broker、資料庫或閘道器的集數需要 Docker（Docker Desktop 或 Docker Engine + Compose）
3. EP11–EP13、EP16–EP18 和實作 01–05 需要自己架的 ThingsBoard（`tb/`）：ThingsBoard 4.4 以上要先在官網申請免費授權金鑰，放進環境變數 `TB_LICENSE_SECRET`（不要寫進檔案），再依 `tb/docker-compose.yml` 開頭的說明安裝。ThingsBoard 用官方示範的預設帳號密碼；檔案裡寫死的權杖和密碼（例如 `Sim_Gateway_01_lab_token`）也只是練習用的。兩種都只能用在本機，接到別的環境前一定要換掉。
4. 進入某一集的資料夾，照該集 README 執行。

Python 3.12+, `pip install -r requirements.txt`; Docker for episodes with brokers, databases or gateways; a self-hosted ThingsBoard (`tb/`, free licence key in the `TB_LICENSE_SECRET` environment variable, never in a file) for EP11–EP13, EP16–EP18 and hands-on 01–05. ThingsBoard uses its public demo accounts, and tokens or passwords written in the files (such as `Sim_Gateway_01_lab_token`) are for practice on your own machine only; replace them before connecting to anything else.

## ⚠️ 安全 Safety

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.

## 👤 作者 Author

**Tuan Anh Nguyen (阮俊英)** · M.S. student, Digital Mechatronics, Chinese Culture University (PCCU), Taiwan

## 授權 License

程式碼採 [MIT](LICENSE)。第三方軟體（ThingsBoard、Eclipse Mosquitto、InfluxDB、PyModbus、asyncua、paho-mqtt…）各自依其授權使用，本 repo 不包含它們的程式碼。Code under the MIT License; third-party software keeps its own licence and is not included here.

程式與文件大部分由 AI 程式助理撰寫。Most of the code and documentation was written by AI coding assistants.
