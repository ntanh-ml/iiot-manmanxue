# EP01 OT 與 IT｜OT and IT

影片 Video：即將上架 · [English below](#english)

> 模擬資料。程式註解目前多為越南文。Simulated data. Code comments are mostly in Vietnamese for now.

## 這一集的練習（約 35 分鐘）

畫出五個角色，用一組模擬資料分清「控制路徑」和「資料路徑」。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
python demo.py
```

結果寫在 `data/i01.json` 和 `data/i01_log.txt`。

**步驟**

1. 在 Sim_Furnace_01 周圍畫出五個角色。
   - 應該看到：控制箭頭和資料箭頭分開畫。
2. 產生一段固定的模擬資料，寫進來源表。
   - 應該看到：每一列都有設備代碼、時間戳記和數值。
3. 複製一份給看板顯示，然後停止更新這份複本。
   - 應該看到：來源表還在進新資料，看板那份停住了。
4. 比較兩邊最後的時間戳記，把看板上的舊資料標出來。
   - 應該看到：分得出「沒有更新」和「來源停了」。

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

<a id="english"></a>
## Exercise (about 35 minutes)

Draw the five roles and use simulated data to separate the control path from the data path.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i01.json` and `data/i01_log.txt`.

**Steps**

1. Draw the five roles around Sim_Furnace_01.
   - Expected: Control arrows and data arrows are drawn separately.
2. Generate a fixed simulated series into the source table.
   - Expected: Every row has a device ID, a timestamp and a value.
3. Copy it for the dashboard, then stop updating the copy.
   - Expected: The source keeps receiving samples; the dashboard copy freezes.
4. Compare the last timestamps and flag stale data on the dashboard.
   - Expected: You can tell "not updated" apart from "source stopped".

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
