# EP18 完整資料管線與故障演練｜End-to-end pipeline and failure drills

影片 Video：即將上架 · [English below](#english)

> 模擬資料。程式註解目前多為越南文。Simulated data. Code comments are mostly in Vietnamese for now.

## 這一集的練習（約 60 分鐘）

從模擬 PLC 到看板和歷史資料做一次驗收，再試三種故意製造的故障。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
docker compose -f ../i06-gateway-bien/docker-compose.yml build   # 先建 i06 的映像
python demo.py   # 需先啟動 ../tb
```

結果寫在 `data/i18.json` 和 `data/i18_log.txt`。影片用的那一次結果放在 `results/i18.json`，可以拿來對照。

**步驟**

1. 打開準備好的服務，送一筆有 ID 的資料。
   - 應該看到：閘道器、ThingsBoard 和歷史庫都記到同一筆、同一個量測時間。
2. 切斷閘道器到 ThingsBoard 的上傳，來源照跑，再接回。
   - 應該看到：補傳後的累積、收到、遺漏、重複和看板新鮮度。
3. 只讓模擬資料的時鐘偏移，連線不動。
   - 應該看到：出現時間偏移旗標，event_time 和 received_at 仍分開。
4. 把 MQTT 那一路從每秒 1 筆直接加到 300 筆，持續約 20 秒，再降回 1 筆；其他設定不變。
   - 應該看到：記錄延遲、佇列、資源和恢復時間。
5. 回到基準，依 ID 從頭到尾核對記錄。
   - 應該看到：每個案例的條件、故障點和觀察結果。

**影片裡的實測結果**（單機自架環境、模擬資料各跑一次；只是參考值，不是產品效能）

| 演練 | 結果 |
|---|---|
| 基準：兩條路逐筆對照 | 用序號對上 40 筆；溫度不同 0 筆；量測時間平均差 352 ms（兩條路各自每秒讀一次模擬 PLC，差在 1 秒內是正常的） |
| 一：切斷閘道器上行 30.7 秒 | 斷線結束時平台最新值已舊 30.8 秒；接回指令執行完之後不到 0.5 秒有新值；補傳 30 筆保留原時間；平台上重複 0 筆；PLC 序號少 2 筆（88、110）。沒斷線那一路同一段只少 88（另外少的 119 在這段之後）。兩條路各自每秒取樣，偶爾會跳過一個序號，所以 88 不是補傳漏掉；110 只有斷線這一路少，可能也是取樣跳過，但這次實驗無法排除補傳漏掉 |
| 二：MQTT 那一路來源時間調快 300 秒，持續 30.5 秒（容許差自訂 5 秒） | 調快期間 30 / 30 筆掛上時間品質標記，期間外 0 / 30 筆；閘道器那一路用讀取時間，不受影響。注意：塞車晚到也會掛同一個標記，標記不代表原因 |
| 三：MQTT 那一路每秒 1 → 300 筆，持續 20.4 秒 | 寫入程式逐筆用 HTTP 寫進時序庫，佇列最多 5,845 筆；6,601 筆的接收延遲中位數約 139 秒、p95 約 260 秒、最長約 274 秒；排隊超過 5 秒的 6,465 筆被標成時間可疑（時鐘其實沒有不準）；降回每秒 1 筆後 290.9 秒排空；按訊息序號核對，歷史庫裡遺失 0、重複 0 |

「重複 0」指的是存下來的資料：ThingsBoard 和 InfluxDB 遇到同一個時間戳會直接覆寫，所以同一筆就算送了兩次，這裡也看不出來。要數重複送達，得在接收端另外計數（做法見 EP08）。

這張表來自 2026-12-10 的舊版程式；演練三的延遲、遺失和重複，是用那一次存下來的資料重新算的，沒有重跑。之後程式改了計數方式：寫入時序庫連續失敗 5 次的資料會另外計數（舊版會誤算成已寫入），演練三改用接收時間和訊息序號核對。2026-12-25 用新版在 Docker 和 ThingsBoard 上整套重跑：基準 40 筆溫度都相同；上行斷線 30.5 秒後，資料補傳回來（兩條路取樣各自獨立，仍會跳過個別序號）；來源時間調快 300 秒的 31 筆全部掛上標記；每秒 300 筆持續 20.9 秒，6,397 筆全部進到時序庫，遺失 0、重複 0，停止加量後約 390 秒排空。這次跑的時候電腦同時在做別的事，所以排空比影片那次慢；表裡保留影片那次的數字。

演練三的數字是本機單次實驗中「逐筆寫入」這個寫法的瓶頸，不代表 MQTT 或時序庫的效能上限。這次實驗沒有啟用 TLS（見 EP15）。

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

<a id="english"></a>
## Exercise (about 60 minutes)

Accept the pipeline from simulated PLC to dashboard and history, then run three deliberate failures.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i18.json` and `data/i18_log.txt`. The run used in the video is kept in `results/i18.json` for comparison.

**Steps**

1. Start the prepared services and send one sample with an ID.
   - Expected: Gateway, ThingsBoard and history store the same sample and time.
2. Cut the gateway–ThingsBoard uplink while the source runs, then restore it.
   - Expected: Backlog, received, missing, duplicates and dashboard freshness after draining.
3. Skew only the simulated data clock, keeping the connection.
   - Expected: A clock-skew flag; event_time and received_at stay separate.
4. Raise the MQTT path from 1 to 300 messages per second for about 20 seconds, then drop back to 1; everything else stays fixed.
   - Expected: Latency, queue, resources and recovery time are logged.
5. Return to baseline and reconcile logs end to end by ID.
   - Expected: Conditions, failure point and observations for each case.

**Results shown in the video** (self-hosted single-machine setup, one run each on simulated data; reference values only, not product performance)

| Drill | Result |
|---|---|
| Baseline: both paths compared record by record | 40 records matched by sequence number; 0 temperature mismatches; measurement time differs by 352 ms on average (each path reads the simulated PLC once per second on its own, so a gap under 1 s is normal) |
| 1: gateway uplink cut for 30.7 s | When the cut ended, the platform's latest value was 30.8 s old; a new value arrived < 0.5 s after the reconnect command returned; 30 buffered records were back-filled with their original timestamps; 0 duplicates stored; 2 PLC sequence numbers missing (88, 110). Over the same window the uncut path skipped only 88 (its other gap, 119, falls after the window). Each path samples once per second on its own and now and then skips a number, so 88 is not a back-fill loss; 110 is missing only on the cut path, probably skipped by sampling too, but this run cannot rule out a back-fill loss |
| 2: source clock on the MQTT path set 300 s ahead for 30.5 s (tolerance set to 5 s) | 30 / 30 records inside the window flagged, 0 / 30 outside; the gateway path uses read time and is unaffected. Note: congestion delays raise the same flag, so a flag does not tell you the cause |
| 3: MQTT path raised from 1 to 300 messages/s for 20.4 s | The consumer writes one record per HTTP request; the queue peaked at 5,845; for 6,601 messages the receive delay was ~139 s median, ~260 s p95, ~274 s max; 6,465 queued > 5 s were flagged as time-suspect (the clocks were fine); after dropping back to 1 message/s the queue took 290.9 s to drain; by message sequence, 0 lost and 0 duplicated in the history database |

"0 duplicates" describes stored data: ThingsBoard and InfluxDB overwrite a point with the same timestamp, so a message delivered twice would not show up here. Counting duplicate deliveries needs a counter at the receiver (see EP08).

This table comes from the version of the code used on 2026-12-10. The delays, losses and duplicates in drill 3 were recalculated from the data stored in that run, not measured again. The counting has changed since: records that fail to reach the database five times in a row are now counted separately (the old version counted them as written), and drill 3 is reconciled by receive time and message sequence. The new version was re-run end to end on Docker and ThingsBoard on 2026-12-25: all 40 baseline records matched; after a 30.5 s uplink cut the buffered data was back-filled (each path samples on its own, so single sequence numbers can still be skipped); all 31 records with the clock 300 s ahead were flagged; at 300 messages/s for 20.9 s, all 6,397 messages reached the database, 0 missing and 0 duplicated, and the queue drained about 390 s after the load stopped. The computer was busy with other work during this run, so draining took longer than in the video; the table keeps the numbers from the video.

Drill 3 measures the bottleneck of writing one record at a time in this single local run, not a limit of MQTT or the time-series database. TLS was not enabled in this run (see EP15).

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
