# EP14 OT 資安：網路分區｜OT security: network zones

影片 Video：即將上架 · [English below](#english)

> 模擬資料。程式註解目前多為越南文。Simulated data. Code comments are mostly in Vietnamese for now.

## 這一集的練習（約 45 分鐘）

看懂分區圖，在實驗環境裡檢查只有核准的資料路徑能通。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
python demo.py   # 會自動用 docker compose 建兩個內部網路
```

結果寫在 `data/i14.json` 和 `data/i14_log.txt`。

**步驟**

1. 畫出 OT、中間區和 IT，寫下每條允許的流向。
   - 應該看到：一張有方向和用途的流向表。
2. 建兩個內部網路，中繼站放在受控的轉送路徑上。
   - 應該看到：服務圖看得出誰接在哪個網路。
3. 透過中繼站讀一筆帶時間戳記的資料。
   - 應該看到：看板照設計的路線收到正確資料。
4. 確認看板不能直接連到模擬 PLC。
   - 應該看到：用名稱和用 IP 都連不到 PLC（名稱查不到、網路不可達）；只測這一組固定的連線，不做掃描。
5. 停掉中繼站，觀察控制迴路和看板。
   - 應該看到：控制迴路照常，看板讀不到資料。

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

<a id="english"></a>
## Exercise (about 45 minutes)

Read a zoning diagram and check that only the approved data path works in the lab.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i14.json` and `data/i14_log.txt`.

**Steps**

1. Draw OT, a middle zone and IT; list each allowed flow.
   - Expected: A flow table with direction and purpose.
2. Create two internal networks with a relay on the controlled path.
   - Expected: The service diagram shows which network each service joins.
3. Read one timestamped sample through the relay.
   - Expected: The dashboard receives the sample along the designed route.
4. Confirm the dashboard cannot reach the simulated PLC directly.
   - Expected: The PLC is unreachable both by name and by IP (name not resolved, network unreachable); only this fixed pair is tested, no scanning.
5. Stop the relay and watch the control loop and the dashboard.
   - Expected: Control keeps running; the dashboard cannot read any data.

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
