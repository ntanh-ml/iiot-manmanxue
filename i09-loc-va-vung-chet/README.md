# EP09 邊緣前處理：死區｜Edge pre-processing: deadband

影片 Video：即將上架 · [English below](#english)

> 模擬資料。程式註解目前多為越南文。Simulated data. Code comments are mostly in Vietnamese for now.

## 這一集的練習（約 45 分鐘）

看哪些資料通過死區，以及傳輸量和可觀察性之間怎麼取捨。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
python demo.py
```

結果寫在 `data/i09.json` 和 `data/i09_log.txt`。

**步驟**

1. 產生一段模擬資料：平穩、雜訊、緩慢爬升和突波。
   - 應該看到：一條取樣間隔相同的參考序列。
2. 一條路每筆都送，一條路只在變化超過全量程 0.5% 才送。
   - 應該看到：兩條路用同一份來源和同一種訊息格式。
3. 自己畫出送出的值和接收端「保持最後一筆」的值（`demo.py` 不會畫圖；資料在 `data/i09.json` 的 `chuoi`：`mau` 原始、`nhan_B` 接收端、`truot_C` 移動平均）。
   - 應該看到：平穩段訊息很少，變化的台階看得到。
4. 另外試一個簡單的平滑。
   - 應該看到：另一條線看得出濾波造成的延遲或削峰。
5. 分段比較訊息數、位元組和誤差。
   - 應該看到：結果表寫清楚條件和漏掉的變化。

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

<a id="english"></a>
## Exercise (about 45 minutes)

See which samples pass a deadband and the trade-off between traffic and observability.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i09.json` and `data/i09_log.txt`.

**Steps**

1. Generate simulated data with steady, noisy, slow-ramp and spike segments.
   - Expected: A reference series with a constant sampling interval.
2. Send every sample on one path; on the other, send only when the change exceeds 0.5% of span.
   - Expected: Both paths use the same source and message format.
3. Plot the sent values and the last-value-hold at the receiver yourself (`demo.py` does not draw charts; the series are under `chuoi` in `data/i09.json`: `mau` raw, `nhan_B` receiver, `truot_C` moving average).
   - Expected: Few messages in quiet periods; the steps remain visible.
4. Try a simple smoothing filter separately.
   - Expected: A separate line shows lag or clipped peaks from filtering.
5. Compare messages, bytes and error per segment.
   - Expected: A results table with conditions and missed changes.

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
