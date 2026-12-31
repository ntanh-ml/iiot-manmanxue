# EP10 時序資料庫｜Time-series database

影片 Video：即將上架 · [English below](#english)

> 模擬資料。程式註解目前多為越南文。Simulated data. Code comments are mostly in Vietnamese for now.

## 這一集的練習（約 55 分鐘）

把同一份模擬資料存進 CSV、SQLite 和 InfluxDB，比較查詢和彙總。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
python demo.py   # 會自動用 docker compose 啟動 InfluxDB（只開在 127.0.0.1）
```

結果寫在 `data/i10.json` 和 `data/i10_log.txt`。

**步驟**

1. 產生一份一百萬筆的資料，原封不動寫進三個目的地（時間、設備、數值都一樣）。
   - 應該看到：一份輸入，總筆數和時間範圍可檢查。
2. 載入後確認同一區間查詢結果一樣。
   - 應該看到：同設備、同時段、同筆數。
3. 記錄資料大小和每次查詢的時間。
   - 應該看到：有單位、索引和快取狀態的表。
4. 建立每分鐘彙總的 bucket，另訂保留期限。
   - 應該看到：看得到不同解析度和兩種保留期限。
5. 確認原始資料過期了，彙總資料還在。
   - 應該看到：記錄寫出觀察時間，包括清理週期。

**解讀結果時要注意**：`demo.py` 的 SQLite 資料表用文字存設備代碼，再另外加索引，不是最精簡的做法。把設備代碼改成整數，並用 `PRIMARY KEY(device, t)` 加 `WITHOUT ROWID`，同一批資料從 59.7 MB 降到約 19 MB，每分鐘彙總快了約一倍。這個版本還沒有和 InfluxDB 重新比速度，也沒有放進 `demo.py`。

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

<a id="english"></a>
## Exercise (about 55 minutes)

Store the same simulated series in CSV, SQLite and InfluxDB and compare queries and aggregation.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i10.json` and `data/i10_log.txt`.

**Steps**

1. Generate one set of one million points and write the same set to all three targets.
   - Expected: One input with a checkable count and time range.
2. Load and confirm the same range query returns the same result.
   - Expected: Same device, time range and row count.
3. Record data size and each query timing.
   - Expected: A table with units, indexes and cache state.
4. Create a per-minute aggregate bucket with its own retention.
   - Expected: Different resolutions and two retention settings are visible.
5. Confirm raw data expired while the aggregate is still kept.
   - Expected: The log records when it was observed, including the cleanup cycle.

**Reading the results**: the SQLite table in `demo.py` stores the device code as text and adds a separate index, which is not the leanest layout. With an integer device code and `PRIMARY KEY(device, t)` plus `WITHOUT ROWID`, the same data drops from 59.7 MB to about 19 MB and the per-minute aggregate runs about twice as fast. This layout has not been timed against InfluxDB again and is not part of `demo.py`.

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
