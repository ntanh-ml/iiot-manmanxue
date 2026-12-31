# EP11 工業儀表板設計｜Industrial dashboard design

影片 Video：即將上架 · [English below](#english)

> 模擬資料。程式註解目前多為越南文。Simulated data. Code comments are mostly in Vietnamese for now.

## 這一集的練習（約 50 分鐘）

為同一條模擬產線設計一個總覽頁和一個診斷頁。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
python demo.py   # 需先啟動 ../tb；截圖需要 Node.js 和 CHROME_PATH
```

結果寫在 `data/i11.json` 和 `data/i11_log.txt`。

**步驟**

1. 載入模擬資料：正常、異常和資料過舊的設備。
   - 應該看到：三種情況各有名稱和時間戳記。
2. 做一個有狀態標示和設備名稱的總覽頁。
   - 應該看到：不用打開圖表就指得出異常在哪裡。
3. 把設備卡片連到詳細頁，時間範圍一致。
   - 應該看到：點到正確設備，趨勢線的 ID 和單位正確。
4. 在模擬來源把異常改成資料過舊。
   - 應該看到：看板顯示兩種不同的提示。
5. 用同一個任務比較兩種版面。
   - 應該看到：時間和對錯分開記錄，兩個情境不混在一起。

**狀態欄的限制**：`active` 看的是「整台設備」有沒有送資料。如果只有溫度停了、壓力還在送，表格會保留舊溫度，仍然顯示「正常」。實際使用時，每個重要欄位都要另外檢查自己的時間戳記。影片錄製後，`demo.py` 補了兩種提示：「？ 沒有溫度」和「資料過期（最後值高溫）」；2026-12-25 在 ThingsBoard 4.4.2 上重跑，兩種提示都有正常顯示。

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

<a id="english"></a>
## Exercise (about 50 minutes)

Design an overview page and a diagnostic page for the same simulated line.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i11.json` and `data/i11_log.txt`.

**Steps**

1. Load simulated data with normal, abnormal and stale devices.
   - Expected: Each case has its own name and timestamp.
2. Build an overview page with status marks and device names.
   - Expected: The abnormal device can be found without opening a chart.
3. Link each device card to a detail page with a consistent time window.
   - Expected: The right device opens with the right ID and unit on the trend.
4. Switch a device from abnormal to stale in the simulated source.
   - Expected: The dashboard shows two different notices.
5. Compare both layouts on the same task.
   - Expected: Time and correctness are recorded per scenario.

**Limit of the status column:** `active` covers the whole device. If only the temperature stops while pressure keeps arriving, the table keeps the old temperature and still shows 正常 (normal); in real use, check the timestamp of every important key. After the video was recorded, `demo.py` gained two more notices, "no temperature" and "stale (last value was high)"; both showed up correctly in a re-run on ThingsBoard 4.4.2 on 2026-12-25.

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
