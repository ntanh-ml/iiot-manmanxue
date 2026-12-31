# EP05 輪詢和推送｜Polling vs. push

影片 Video：即將上架 · [English below](#english)

> 模擬資料。程式註解目前多為越南文。Simulated data. Code comments are mostly in Vietnamese for now.

## 這一集的練習（約 55 分鐘）

用同一組輸入、同一套量測規則，比較 Modbus 輪詢、OPC UA 訂閱和 MQTT 推送。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
docker compose -f ../i04-mqtt/docker-compose.yml up -d
python demo.py
```

結果寫在 `data/i05.json` 和 `data/i05_log.txt`。

**步驟**

1. 準備 50 個點的重播資料：一段很少變、一段集中變化。
   - 應該看到：一份共用事件檔，每次變化有編號。
2. 照同一個資料新鮮度目標，設定三種方式的週期。
   - 應該看到：設定表寫出實際週期、批次和 QoS。
3. 同一份輸入走過每一種設定，寫記錄。
   - 應該看到：每筆記錄有送出時間、收到時間和序號。
4. 算雙向位元組數、p50／p95 延遲、遺漏和重複。
   - 應該看到：各欄分開算，不把遺漏的樣本跳過。
5. 很少變和集中變化兩種情況分開解讀。
   - 應該看到：結論附測試設定，不排總名次。

**解讀結果時要注意**

- MQTT 的 `byte_moi_giay` 只算代理伺服器到接收端；發佈端那一段另外記在 `byte_nguon_toi_broker`。兩段相加，平靜時每秒約 118 位元組，和 Modbus 一秒輪詢的 121 差不多。
- 100 毫秒的短脈衝，200 毫秒輪詢和 OPC UA 佇列 1 平均都大約看到一半，次數每次執行都會變。
- 佇列 10 能全部看到，是因為 `asyncua` 伺服器一寫入就通知；按固定間隔取樣的伺服器仍可能漏掉。

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

<a id="english"></a>
## Exercise (about 55 minutes)

Compare Modbus polling, OPC UA subscriptions and MQTT push with the same input and the same measurement rules.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i05.json` and `data/i05_log.txt`.

**Steps**

1. Prepare a 50-tag replay with a quiet segment and a burst segment.
   - Expected: One shared event file with an ID per change.
2. Configure the three paths for the same freshness target.
   - Expected: A configuration table with actual periods, batching and QoS.
3. Replay the same input through each configuration and log it.
   - Expected: Each log has send time, receive time and sequence number.
4. Compute two-way bytes, p50/p95 latency, missing and duplicate samples.
   - Expected: Separate columns; missing samples are not skipped.
5. Interpret the quiet and burst cases separately.
   - Expected: Conclusions carry their configuration; no overall ranking.

**Reading the results**

- For MQTT, `byte_moi_giay` counts only the broker-to-receiver leg; the publisher leg is in `byte_nguon_toi_broker`. Together they come to about 118 bytes/s in the quiet segment, close to the 121 of 1 s Modbus polling.
- Of the 100 ms pulses, 200 ms polling and OPC UA with queue 1 each see about half on average; the count changes from run to run.
- Queue 10 sees every pulse because the `asyncua` server notifies on each write; a server that samples at fixed intervals could still miss some.

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
