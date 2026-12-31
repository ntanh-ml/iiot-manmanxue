# EP16 Docker Compose 重建 IIoT 環境｜Rebuilding the IIoT lab with Docker Compose

影片 Video：即將上架 · [English below](#english)

> 模擬資料。程式註解目前多為越南文。Simulated data. Code comments are mostly in Vietnamese for now.

## 這一集的練習（約 55 分鐘）

看懂一份 Compose 檔：相依、網路、資料保存，並重建實驗環境。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
docker compose -f ../i06-gateway-bien/docker-compose.yml build   # 先建 i06 的映像
python demo.py   # 需先啟動 ../tb；密碼和 token 會自動產生在 .lab.env（不進 git）
```

結果寫在 `data/i16.json` 和 `data/i16_log.txt`。

**步驟**

1. 列出每個服務的角色和版本。
   - 應該看到：服務、映像、資料和就緒條件的表。
2. 用範例設定把整組服務建起來。
   - 應該看到：各元件依序就緒，記錄讀得出資料路徑。
3. 送一筆模擬資料，在看板和歷史資料庫查。
   - 應該看到：同一個 ID 在兩邊出現，量測時間相同。
4. 重建一個容器，保留指定的 volume。
   - 應該看到：歷史和設定照設計保留下來。
5. 把同一份設定搬到另一個相容的測試環境。
   - 應該看到：一張 CPU、就緒時間和收到資料的對照表。

**影片裡的實測結果**（本機 Docker，映像檔先下載好，模擬資料各跑一次；不是產品效能）

| 測試 | 結果 |
|---|---|
| 第一次 `docker compose up`（就緒時間） | 代理伺服器 10.3 s、模擬設備 12.4 s；時序庫 10.3 s 開始跑、20.9 s 才通過健康檢查；閘道器、橋接、寫入程式沒設健康檢查（只顯示執行中） |
| 第一筆模擬值 | 平台 14.4 s、時序庫 23.2 s |
| 代理伺服器停 16 秒再重啟 | 橋接和寫入程式自動重連；重啟後 1.6 s 有新資料；停掉期間 16 / 16 筆補進時序庫（`persistence true`、`clean_session=False`、QoS 1，都不是預設值；停機期間資料先放在橋接程式的記憶體佇列，橋接程式若同時重啟就會遺失） |
| 容器移除再重建（具名資料卷） | 舊資料 101 → 101 筆；12.2 s 後平台和時序庫都收到新值 |
| 同一台電腦另開新環境（不是真的工業電腦；同一份描述檔＋複製資料卷） | 8.6 s 後兩條路都收到新值；舊資料 134 / 134 筆讀回 |

上表是 2026-12-10 影片那次的結果，用的是舊版程式。2026-12-25 用新版 `app.py` 在 Docker 上整套重跑：代理伺服器停 17 秒，期間的 17 筆都補進時序庫；重建容器後，舊資料 109 / 109 筆還在；另開新環境，144 / 144 筆讀回。就緒時間每次不同，表裡保留影片那次的數字。新版改了兩點：

- InfluxDB 寫入成功後才回 ACK，寫入失敗就一直重試。2026-12-25 在 Docker 上把 InfluxDB 停掉約 40 秒再啟動，收到的 108 筆有效資料全部寫入，沒有剩下。舊版在模擬測試裡（同樣故障 40 秒，60 筆）會少 8 筆。Mosquitto 預設最多替每個用戶端排 1,000 筆，每秒一筆約 17 分鐘，故障更久，新資料就會被丟掉。
- 內容錯誤的訊息會略過並計數（`tin_hong`），不會讓寫入程式停住。

`gw/tb_gateway.json` 裡的 `Sim_Gateway_i16_lab_token` 是固定的練習用權杖，僅供本機使用；接到別的環境前一定要換掉。

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

<a id="english"></a>
## Exercise (about 55 minutes)

Read a Compose file — dependencies, networks, persisted data — and rebuild the lab.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i16.json` and `data/i16_log.txt`.

**Steps**

1. List each service and its version.
   - Expected: A table of services, images, data and readiness checks.
2. Bring up the stack from the sample configuration.
   - Expected: Components become ready in order; the log shows the data path.
3. Send one simulated sample and look it up in the dashboard and history.
   - Expected: The same ID appears in both with the same measurement time.
4. Recreate a container while keeping its volume.
   - Expected: History and configuration survive as designed.
5. Move the same configuration to another compatible test environment.
   - Expected: A comparison of CPU, readiness time and received samples.

**Results shown in the video** (local Docker, images pulled in advance, one run each on simulated data; not product performance)

| Test | Result |
|---|---|
| First `docker compose up` (time to ready) | Broker 10.3 s, simulated device 12.4 s; time-series DB running at 10.3 s but healthy only at 20.9 s; gateway, bridge and writer have no health check (shown as running) |
| First simulated value | Platform 14.4 s, time-series DB 23.2 s |
| Broker stopped for 16 s, then restarted | Bridge and writer reconnect automatically; new data 1.6 s after restart; 16 / 16 points from the outage reach the DB (`persistence true`, `clean_session=False`, QoS 1, none of them defaults; during the outage the points wait in the bridge's memory and are lost if the bridge restarts too) |
| Containers removed and recreated (named volume) | Old data 101 → 101 points; platform and DB receive new values after 12.2 s |
| New environment on the same computer (not a real industrial PC; same Compose file + copied volume) | Both paths receive new values after 8.6 s; old data 134 / 134 points read back |

The table shows the run made for the video on 2026-12-10, with the earlier code. The current `app.py` was re-run end to end on Docker on 2026-12-25: with the broker down for 17 s, all 17 points from the outage reached the database; after recreating the containers 109 / 109 old points were still there; the new environment read back 144 / 144. Start-up times vary from run to run, so the table keeps the ones from the video. Two things changed:

- A message is acknowledged only after InfluxDB has stored it, and failed writes are retried until they succeed. On 2026-12-25 we stopped InfluxDB on Docker for about 40 s and started it again: all 108 valid messages received were stored and none were left waiting. In a simulated test (same 40 s outage, 60 points) the earlier code lost 8. By default Mosquitto queues up to 1,000 messages per client, about 17 minutes at one per second; in a longer outage new data is dropped.
- Messages with invalid content are skipped and counted (`tin_hong`) instead of stopping the writer.

`Sim_Gateway_i16_lab_token` in `gw/tb_gateway.json` is a fixed practice token for local use only; replace it before connecting to anything else.

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
