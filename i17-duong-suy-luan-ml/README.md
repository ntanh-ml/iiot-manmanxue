# EP17 機器學習推論接上看板｜Serving ML predictions to the dashboard

影片 Video：即將上架 · [English below](#english)

> 模擬資料。程式註解目前多為越南文。Simulated data. Code comments are mostly in Vietnamese for now.

## 這一集的練習（約 55 分鐘）

把已鎖定的模型結果用獨立的資料流送上看板，檢查時間和輸入品質。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
python demo.py   # 需先啟動 ../tb；模型參數在 v29.json（取自 ML 慢慢學 EP28）
```

結果寫在 `data/i17.json` 和 `data/i17_log.txt`。影片用的那一次結果放在 `results/i17.json`，可以拿來對照。

**步驟**

1. 照 notebook 鎖定模型版本和特徵表。
   - 應該看到：設備、單位、視窗截止時間和預測時點的 schema。
2. 重播資料經過 broker，依事件時間組視窗。
   - 應該看到：每個視窗只用預測時點已經有的資料。
3. 同一份輸入，比較線上和離線的特徵與結果。
   - 應該看到：對照表指出一致，或不一致的原因。
4. 故意少一個感測器，或讓資料晚到。
   - 應該看到：看板標出缺／舊輸入，不把舊結果當新結果。四個感測器同一分鐘都沒來，也會標成「資料不全」；連續 3 秒沒有新的一分鐘資料，會標成「來源中斷」；量測時間跑到未來的資料會丟掉並記下來。這三項是影片實測之後補上的，影片那一次沒有測；`demo.py` 的固定情境也不會觸發，要看到得自己改程式，例如讓來源提早停。
5. 在獨立資料流上顯示預測和區間，等有答案再核對。
   - 應該看到：看得到模型版本、預測時點和可以評估的日期。

**影片裡的實測結果**（單機自架環境、模擬資料各跑一次；只是參考值，不是產品效能）

這張表來自 2026-12-10 影片那次的程式。之後改了缺資料和斷線的處理；2026-12-25 用新版在 Docker 和 ThingsBoard 上重跑，234 / 6 / 174 / 60 和差距 0 都一樣，延遲則每次不同，表裡保留影片那次的數字。

| 檢查 | 結果 |
|---|---|
| 讀入 EP28 區間模型參數（沒有重新訓練），用 43,140 筆模擬資料驗算 | 覆蓋率 0.91351，和 EP28 原本的 0.91351 相同（差 0） |
| 線上 vs 離線（本機代理伺服器重播 240 分鐘，每 0.25 秒送 1 分鐘） | 234 分鐘產出預測，最大差距 0 |
| 真值是否到齊 | 234 筆預測裡 174 筆已有 60 分鐘後的真值，60 筆還在等 |
| 缺值與晚到（等待期限自訂 2 分鐘） | 含氧量缺 5 分鐘＋爐溫一筆晚到 3 分鐘（超過期限，丟棄）→ 6 分鐘標成「資料不全」；進料量晚到 1 分鐘，期限內湊齊，結果和離線一樣 |
| 資料進到程式（中位數 / p95） | 3.18 / 9.31 ms |
| 小型線性模型計算（中位數 / p95） | 0.05 / 0.13 ms |
| 送到本機 ThingsBoard 存好，20 筆（中位數 / p95） | 106.79 / 127.37 ms（含每 20 ms 查詢一次的等待） |

送上看板的預測欄位：`pred_tph`（點預測）、`lo_tph` / `hi_tph`（預測區間）、`ts`（預測時間）、`target`（`steam_tph_next_60min_mean`）、`model_version`、`status`（`OK` / 資料不全 / 來源中斷）。

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

<a id="english"></a>
## Exercise (about 55 minutes)

Send a locked model’s output to the dashboard on its own stream and check timing and input quality.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i17.json` and `data/i17_log.txt`. The run used in the video is kept in `results/i17.json` for comparison.

**Steps**

1. Lock the model version and feature table from the notebook.
   - Expected: A schema of devices, units, window cut-off and prediction time.
2. Replay data through the broker and build windows by event time.
   - Expected: Each window uses only data available at prediction time.
3. Compare online and offline features and results for the same input.
   - Expected: A table shows agreement or the reason for a mismatch.
4. Drop one sensor or delay samples.
   - Expected: The dashboard flags missing/stale inputs instead of reusing old results. A minute with all four sensors missing is flagged as incomplete too, and 3 s without data for a new minute is flagged as 來源中斷 (source lost); samples time-stamped in the future are dropped and logged. All three were added after the run in the video and were not part of it. The fixed scenario in `demo.py` does not trigger them either: edit the script to see them, for example by stopping the source early.
5. Show the prediction and interval on a separate stream; verify once labels arrive.
   - Expected: Model version, prediction time and evaluation date are visible.

**Results shown in the video** (self-hosted single-machine setup, one run each on simulated data; reference values only, not product performance)

This table comes from the run made for the video on 2026-12-10. The handling of missing data and lost sources has changed since. The new version was re-run on Docker and ThingsBoard on 2026-12-25 and gave the same 234 / 6 / 174 / 60 and zero difference. Latencies vary from run to run; the table keeps the ones from the video.

| Check | Result |
|---|---|
| EP28 interval-model parameters loaded (no retraining), checked on 43,140 simulated rows | Coverage 0.91351, identical to EP28's 0.91351 (difference 0) |
| Online vs offline (240 minutes replayed through the local broker, one minute every 0.25 s) | 234 minutes produced a prediction; maximum difference 0 |
| Ground truth available | Of 234 predictions, 174 already have the value 60 minutes later; 60 are still waiting |
| Missing and late data (wait limit set to 2 minutes) | O₂ missing for 5 minutes + one furnace-temperature message 3 minutes late (past the limit, dropped) → 6 minutes flagged as incomplete; a feed-rate message 1 minute late arrived within the limit and gave the same result as offline |
| Data reaching the program (median / p95) | 3.18 / 9.31 ms |
| Small linear model computation (median / p95) | 0.05 / 0.13 ms |
| Stored in local ThingsBoard, 20 samples (median / p95) | 106.79 / 127.37 ms (includes waiting for a query every 20 ms) |

Prediction keys sent to the dashboard: `pred_tph` (point forecast), `lo_tph` / `hi_tph` (prediction interval), `ts` (prediction time), `target` (`steam_tph_next_60min_mean`), `model_version`, `status` (`OK` / 資料不全 incomplete / 來源中斷 source lost).

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
