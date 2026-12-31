# EP02 Modbus TCP｜Modbus TCP

影片 Video：即將上架 · [English below](#english)

> 模擬資料。程式註解目前多為越南文。Simulated data. Code comments are mostly in Vietnamese for now.

## 這一集的練習（約 45 分鐘）

讀一個模擬的保持暫存器，對應參考編號和位址偏移，拆解 MBAP 標頭。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
python demo.py
```

結果寫在 `data/i02.json` 和 `data/i02_log.txt`。

**步驟**

1. 為第一個暫存器建表，填入 265 和單位約定。
   - 應該看到：表上同時有 40001 和偏移 0。
2. 啟動模擬伺服器和用戶端，讀一個保持暫存器。
   - 應該看到：記錄裡的請求和回應有同一個交易編號。
3. 從記錄拆出 MBAP 欄位。
   - 應該看到：分得出 Transaction ID、Protocol ID、Length、Unit Identifier。
4. 改變單位約定再讀一次。
   - 應該看到：暫存器的值不變，顯示方式改變。
5. 記錄輪詢週期，量一問一答的時間。
   - 應該看到：得到一張有單位、有執行條件的量測表。

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

<a id="english"></a>
## Exercise (about 45 minutes)

Read a simulated holding register, map the reference number to its offset, and decode the MBAP header.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i02.json` and `data/i02_log.txt`.

**Steps**

1. Tabulate the first register: value 265 and its unit convention.
   - Expected: The table shows both 40001 and offset 0.
2. Start the simulated server and client and read one holding register.
   - Expected: Request and response in the log share the same transaction ID.
3. Decode the MBAP fields from the log.
   - Expected: Transaction ID, Protocol ID, Length and Unit Identifier are separated.
4. Change the unit convention and read again.
   - Expected: The register value stays the same; only its display changes.
5. Record the polling period and time each request–response.
   - Expected: A table of measurements with units and run conditions.

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
