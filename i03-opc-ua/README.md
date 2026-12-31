# EP03 OPC UA｜OPC UA

影片 Video：即將上架 · [English below](#english)

> 模擬資料。程式註解目前多為越南文。Simulated data. Code comments are mostly in Vietnamese for now.

## 這一集的練習（約 45 分鐘）

瀏覽模擬的 OPC UA 節點樹，把 NodeId 和數值、資料型別、單位連起來。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
python demo.py
```

結果寫在 `data/i03.json` 和 `data/i03_log.txt`。

**步驟**

1. 設計 DemoPlant → LineA → Sim_Furnace_01 → Temperature 的節點樹。
   - 應該看到：物件、變數和單位放在正確的位置。
2. 啟動模擬伺服器，用戶端瀏覽 Objects。
   - 應該看到：模擬節點和它們的父子關係。
3. 讀 Value、DataType 和 EngineeringUnits。
   - 應該看到：一張屬性表，數值附單位。
4. 換成拿掉單位屬性的模型再讀。
   - 應該看到：還讀得到數值，但單位要另外查文件。

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

<a id="english"></a>
## Exercise (about 45 minutes)

Browse a simulated OPC UA address space and link a NodeId to its value, data type and unit.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i03.json` and `data/i03_log.txt`.

**Steps**

1. Design the tree DemoPlant → LineA → Sim_Furnace_01 → Temperature.
   - Expected: Objects, variables and units sit in the right places.
2. Start the simulated server and browse Objects from a client.
   - Expected: The simulated nodes and parent–child relations appear.
3. Read Value, DataType and EngineeringUnits.
   - Expected: An attribute table with the value and its unit.
4. Repeat with a model that has no unit attribute.
   - Expected: The value is still readable, but the unit needs separate documentation.

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
