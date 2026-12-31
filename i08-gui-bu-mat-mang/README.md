# EP08 斷線補傳｜Store and forward

影片 Video：即將上架 · [English below](#english)

> 模擬資料。程式註解目前多為越南文。Simulated data. Code comments are mostly in Vietnamese for now.

## 這一集的練習（約 50 分鐘）

上傳網路斷線時先把資料存在本地，恢復後自動補傳，並檢查重複和順序。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
python demo.py
```

結果寫在 `data/i08.json` 和 `data/i08_log.txt`。影片用的那一次結果放在 `results/i08.json`，可以拿來對照。

**步驟**

1. 每筆資料都有設備鍵和不重複的序號。
   - 應該看到：每筆有 ID、event_time 和 seq。
2. 模擬斷線十分鐘，來源照樣產生資料。
   - 應該看到：SQLite 裡未送出的筆數一直增加。
3. 恢復連線，限速補傳，收到確認才標記為已送。
   - 應該看到：佇列變短，接收端收到帶舊量測時間的資料。
4. 目的端已存好後故意弄丟一次確認，讓它重送。
   - 應該看到：同一個鍵在目的端還是只有一筆。
5. 對照來源、目的和剩下的佇列。
   - 應該看到：一張遺漏／重複和補傳時間的表。

**影片那一次的結果**（單機、模擬資料，跑一次；只是參考值，不是產品效能）

![斷線期間積在本地的筆數](results/i08_ton.png)

| 檢查 | 結果 |
|---|---|
| 產生 / 目的端收到 | 1,680 / 1,680 筆（兩台模擬裝置，每秒各 1 筆） |
| 遺漏、多出來的 | 0、0 |
| 斷線 10 分鐘最多積了 | 1,200 筆 |
| 恢復後補完 | 34.5 秒（每批 20 筆，批次間停 0.5 秒） |
| 最舊的一筆晚了 | 599.5 秒；平常中位數 0.25 秒 |
| 故意弄丟一次確認 | 重送 20 筆，目的端認出重複，沒有再存一次 |

程式現在也會核對每筆的量測時間、數值（`sai_noi_dung`）和到達順序（`nguoc_thu_tu`），兩個都應該是 0；影片那一次還沒有這兩項。2026-12-24 用現在的程式重跑一次：1,680 筆全部收到，遺漏、多出、內容不符、順序顛倒都是 0，重送的 20 筆沒有重複存；最多積了 1,202 筆，33.4 秒補完。和時間有關的數字每次會差一點。

沒有測的：寫入途中突然斷電。序號要接著本地佇列裡最大的那一號往下編；如果重新啟動後又從 1 開始，新資料的鍵會和舊資料一樣，目的端會當成重複丟掉，而且看不出少了資料。如果會清掉已送出的資料，最大的序號要另外存。

這支示範每次都從新的暫存資料夾開始，量測時間是「程式啟動後的秒數」，重新啟動就歸零。真的要用在會重新啟動的設備上，請改存 UTC 時間。

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

<a id="english"></a>
## Exercise (about 50 minutes)

Keep records locally while the uplink is down, forward them afterwards, and check duplicates and order.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i08.json` and `data/i08_log.txt`. The run used in the video is kept in `results/i08.json` for comparison.

**Steps**

1. Give every sample a device key and a unique sequence number.
   - Expected: Each sample has an ID, event_time and seq.
2. Cut the simulated uplink for ten minutes while the source keeps producing.
   - Expected: Unsent rows pile up in SQLite.
3. Restore the link, drain at a limited rate, mark as sent only after acknowledgement.
   - Expected: The queue shrinks; the receiver stores data with the original measurement times.
4. Drop one acknowledgement after the target has stored the record, forcing a resend.
   - Expected: The target still holds only one record per key.
5. Reconcile source, target and remaining queue.
   - Expected: A table of missing/duplicate counts and forwarding time.

**Results of the run in the video** (one machine, simulated data, one run; reference values, not product performance; chart above: records waiting locally, grey = uplink down)

| Check | Result |
|---|---|
| Produced / stored at the target | 1,680 / 1,680 (two simulated devices, one record per second each) |
| Missing, extra | 0, 0 |
| Largest backlog during the 10-minute cut | 1,200 records |
| Time to drain after reconnecting | 34.5 s (batches of 20, 0.5 s apart) |
| Oldest record on arrival | 599.5 s late; normal median 0.25 s |
| One acknowledgement dropped on purpose | 20 records resent, recognised as duplicates, not stored again |

The script now also compares each record's measurement time and value (`sai_noi_dung`) and the arrival order (`nguoc_thu_tu`); both should be 0. The run in the video did not have these two checks. Re-run on 2026-12-24 with the current code: all 1,680 records arrived; missing, extra, wrong content and out of order were all 0; the 20 resent records were not stored twice; the backlog peaked at 1,202 and drained in 33.4 s. Timing-related numbers vary slightly between runs.

Not tested: losing power in the middle of a write. Sequence numbers must continue from the largest one in the local queue; if they restart from 1 after a reboot, new samples reuse old keys and the receiver silently drops them as duplicates. If you purge sent rows, store the largest number separately.

Each run of this demo starts in a new temporary folder, and measurement time is "seconds since the program started", so it returns to zero after a restart. For equipment that can reboot, store UTC time instead.

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
