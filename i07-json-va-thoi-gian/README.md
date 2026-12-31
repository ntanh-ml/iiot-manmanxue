# EP07 JSON、時間戳記與單位｜JSON, timestamps and units

影片 Video：即將上架 · [English below](#english)

> 模擬資料。程式註解目前多為越南文。Simulated data. Code comments are mostly in Vietnamese for now.

## 這一集的練習（約 40 分鐘）

統一兩個模擬來源的時間、單位和結構，同時保留品質資訊。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
python demo.py
```

結果寫在 `data/i07.json` 和 `data/i07_log.txt`。

**步驟**

1. 準備同一時刻的兩筆資料：一筆 UTC、一筆帶時區偏移。
   - 應該看到：兩個時間字串不同，換算後是同一刻。
2. 統一成 UTC，量測時間和接收時間分開放。
   - 應該看到：兩個時間欄格式一致，來源時間沒被蓋掉。
3. 把一個 °F 的值換成 °C，保留原值。
   - 應該看到：表上看得出原單位和換算方式。
4. 加入型別錯誤、缺時間或時鐘偏移的資料。
   - 應該看到：驗證器把結構錯誤和時間品質旗標分開。
5. 檢查欄位和型別，並存一張對照表。
   - 應該看到：有合格的 JSON 範例，每筆被標記的資料都有原因。

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

<a id="english"></a>
## Exercise (about 40 minutes)

Normalise time, units and schema for two simulated sources while keeping quality information.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i07.json` and `data/i07_log.txt`.

**Steps**

1. Prepare two records of the same moment, one in UTC and one with an offset.
   - Expected: Different strings, the same instant after conversion.
2. Normalise to UTC and keep event_time and received_at separate.
   - Expected: Two time columns in one format; the source time is not overwritten.
3. Convert one °F value to °C and keep the original.
   - Expected: The table shows the original unit and the conversion used.
4. Add records with a wrong type, a missing time or a skewed clock.
   - Expected: The validator separates field/type errors from time-quality flags.
5. Check fields and types, and save a comparison table.
   - Expected: Valid JSON examples and a reason for every flagged record.

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
