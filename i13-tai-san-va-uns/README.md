# EP13 資產模型與 UNS｜實作 04：把爐子掛上資產樹，新設備自己出現在總覽

影片 Video：即將上架 · [English below](#english)

這個資料夾給兩支影片用：

- **實作 04**（下面的步驟）：在 ThingsBoard 建一棵資產樹，再做一張跟著樹走的總覽。
- **[EP13 的練習](#ep13)**：`demo.py` 把 12 台模擬設備整理成一棵樹，檢查篩選結果。

> 以 **ThingsBoard 4.4.2**（自架，Docker）和 Windows PowerShell 5.1 為例，新版畫面可能不同。裝置名稱和數值都是模擬的，只在自己電腦的 127.0.0.1 操作。
> 截圖是實際操作時的畫面，橘框標出要按的地方。

## 你會做到

```
DemoPlant ─Contains→ LineA ─Contains→ Sim_Furnace_01、Sim_Furnace_02
          └Contains→ LineB ─Contains→ Sim_Furnace_03（後來再加 Sim_Furnace_04）
```

再做一張 `DemoPlant Overview`，只列出這座廠區底下的爐子。新裝一台掛進樹裡，總覽就多一列，儀表板不用改。

## 0. 準備

先做完[實作 03 的第 0 步](../i12-thiet-ke-canh-bao/README.md)：`Sim_Furnace_01–03`（設定檔 `Sim_Furnace`）正在送 `temperature_c`。模擬程式停了，就再執行一次 `python sim_furnaces.py`。

## 1. 建立三個資產

1. 左側 **裝置與資產 → 資產** → 右上 **新增資產** → 再選一次新增資產。
2. **名稱** 填 `DemoPlant`（廠區），**資產設定檔** 用預設的 `default` → **新增**。

   ![新增資產 DemoPlant](img/01_new_asset.png)

3. 用同樣的方法建 `LineA`、`LineB`（產線）。

**應該看到**：清單有三個資產。現在它們只是三個名字，彼此還沒有關係。

![三個資產](img/02_three_assets.png)

## 2. 用關聯把樹接起來

1. 打開 `DemoPlant` → **關聯** 分頁 → 方向選 **從** → 按 **＋**。

   ![關聯分頁](img/03_relations_tab.png)

2. **關聯類型** 選 `Contains`，目標實體類型選 **資產**，選 `LineA` → **新增**。`LineB` 也一樣。

   ![DemoPlant 包含 LineA](img/04_add_relation.png)

   **應該看到**：`DemoPlant` 底下有 `LineA` 和 `LineB`。

   ![DemoPlant 的關聯](img/05_plant_relations.png)

3. 打開 `LineA`，一樣用 `Contains`，但目標實體類型改選 **裝置**，加上 `Sim_Furnace_01` 和 `Sim_Furnace_02`。

   ![LineA 包含 Sim_Furnace_01](img/06_add_relation_device.png)

   ![LineA 的關聯](img/07_linea_relations.png)

4. 打開 `LineB`，加上 `Sim_Furnace_03`。

   ![LineB 的關聯](img/08_lineb_relations.png)

**最容易弄反的地方**：方向。選成「到」，就變成產線包含廠區，下一步的查詢會找不到爐子。

## 3. 總覽只抓這棵樹上的裝置

1. **監控 → 儀表板 → 新增儀表板**，標題 `DemoPlant Overview` → **新增**。會直接進入編輯模式。

   ![建立 DemoPlant Overview](img/09_new_dashboard.png)

2. **別名 → 新增別名**，名稱 `Plant devices`，照下表填：

   | 欄位 | 值 | 為什麼 |
   |---|---|---|
   | 篩選器類型 | 關聯查詢 | 照「掛在哪裡」找，不是照裝置類型找 |
   | 根實體 | 資產 `DemoPlant` | 從廠區往下找 |
   | 方向 | 從 | 和第 2 步的箭頭同方向 |
   | 最大關聯層級 | `2` | 廠區 → 產線 → 爐子，要走兩層 |
   | 關聯篩選器 | `Contains`，實體類型只選 **裝置** | 不要列出產線 |

   ![根實體、方向和層級](img/10_alias_root_level.png)

   ![關聯篩選器只選裝置](img/11_alias_filter.png)

3. **新增小工具 → 所有小工具 → Entities table**，實體別名選 `Plant devices`，**新增欄** 加上 `temperature_c` → **新增 → 儲存**。

   ![裝置表的別名和欄位](img/12_table_column.png)

**應該看到**：只有三台爐子。

![總覽列出三台爐子](img/13_table_three_rows.png)

**如果不行**

- 多出 `LineA`、`LineB` 兩列 → 關聯篩選器忘了只選「裝置」，就會像這樣：

  ![沒有只選裝置時，產線也被列出來](img/14_table_wrong_filter.png)

- 一列都沒有 → 先看第 2 步的關聯方向，再看層級是不是還停在 1。

## 4. 新裝一台，畫面不用改

1. **裝置 → 新增裝置**：名稱 `Sim_Furnace_04`，裝置設定檔 `Sim_Furnace` → **新增** → 複製存取權杖。

   ![新增 Sim_Furnace_04](img/15_add_furnace04.png)

2. 打開 `LineB` → **關聯** → 用 `Contains` 掛上 `Sim_Furnace_04`。

   ![LineB 底下有兩台爐子](img/16_lineb_two_furnaces.png)

3. 用實作 01 的指令替它送一筆溫度：

   ```powershell
   $env:TB_TOKEN = '<Sim_Furnace_04 的權杖>'
   docker run --rm eclipse-mosquitto:2.0.23 mosquitto_pub -h host.docker.internal -p 1884 -t v1/devices/me/telemetry -u $env:TB_TOKEN -m '{\"temperature_c\":851.5}'
   ```

**應該看到**：打開 `DemoPlant Overview`，已經多了一列 `Sim_Furnace_04`，儀表板一個設定都沒改。（表格預設不顯示小數，851.5 會顯示成 852。）

![總覽多了一列](img/17_table_four_rows.png)

**新爐子沒出現**：先查它有沒有掛進 `LineB`，再查關聯方向。

## 5. 顯示名稱可以改，鍵名不要動

**改顯示名稱**

1. 打開 `Sim_Furnace_01` → 鉛筆 → **標籤** 填「一號爐」→ 按 ✓ 存檔。

   ![在標籤欄填一號爐](img/18_label.png)

2. 回到總覽。**名稱** 那一欄已經顯示「一號爐」，因為這一欄用的是 `displayName`。
3. 想兩個一起對照：編輯裝置表，**新增欄**，鍵選 `label` → **套用**。

   ![新增 label 欄](img/19_label_column.png)

   ![標籤欄的結果](img/20_label_result.png)

裝置本身的名稱還是 `Sim_Furnace_01`，沒有變。

**改鍵名會怎樣**：只對 `Sim_Furnace_04` 試一次，把鍵名寫成 `temp`：

```powershell
docker run --rm eclipse-mosquitto:2.0.23 mosquitto_pub -h host.docker.internal -p 1884 -t v1/devices/me/telemetry -u $env:TB_TOKEN -m '{\"temp\":852.0}'
```

**應該看到**：最新遙測變成兩個鍵。舊資料留在 `temperature_c`，新資料存進 `temp`，兩邊不會自動接起來。

![同一台裝置出現兩個鍵](img/21_two_keys.png)

看完再用 `temperature_c` 送一筆，恢復正常。

| | 可以隨時改嗎 |
|---|---|
| 標籤（顯示名稱） | 可以，給人看的 |
| 鍵名（`temperature_c`） | 定了就不要隨便動，圖表和規則都靠它 |

## 查不到東西，照這個順序查

1. **關聯方向**：是不是「從」，箭頭從廠區往下？
2. **層級**：是不是 2？
3. **實體類型**：是不是只選「裝置」？

## 沒有截圖的部分

- 第 4、5 步的終端機：用文字列出指令。
- 改標籤之後，實作 03 溫度圖那條線的樣子：這一次沒有拍。想確認的話，打開自己的 `Furnace Overview` 看 `Sim_Furnace_01`。

---

<a id="ep13"></a>
## EP13 的練習（約 50 分鐘）

> 影片裡的主題名稱（`demo/line-a/line-a-pump01`）是示意，程式實際用的是 `demo/linea/sim_pump_a01/telemetry`。程式註解目前多為越南文。

把 12 台模擬設備整理成一棵樹，檢查篩選結果前後一致。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
python demo.py   # 需先啟動 ../tb
```

要用 `tb/docker-compose.yml` 開頭註解裡的 `curl` 指令載入示範資料（示範租戶帳號），`demo.py` 才能登入。

結果寫在 `data/i13.json` 和 `data/i13_log.txt`。

**步驟**

1. 建立 DemoPlant 和兩條產線、12 台模擬泵浦。
   - 應該看到：ID 固定，顯示名稱另外放。
2. 依產線和設備在 demo 命名空間下訂主題。
   - 應該看到：某個訂閱者只收到它訂的那一組。
3. 照對應表建立產線資產，連結設備。
   - 應該看到：ThingsBoard 看到正確的設備數和父子關係。
4. 故意讓兩台的顯示名稱一樣，ID 不同。
   - 應該看到：導覽還是選到正確的設備。
5. 改變產線篩選，核對對應表版本。
   - 應該看到：broker 和資產樹的結果該一致的地方一致。

**影片裡的實測結果**（本機自架 ThingsBoard，模擬資料跑一次；不是平台效能數據）

| 檢查 | 結果 |
|---|---|
| 清單數目 | 來源 12 台、平台 12 台，沒少也沒多 |
| 依產線篩選 | Sim_LineA：關聯 6 台、查詢 6 台；Sim_LineB：關聯 6 台、查詢 6 台；沒有混進別條線 |
| 同名「一號泵」 | Sim_Pump_A01 2.14 bar、Sim_Pump_B01 2.74 bar，分得開 |
| 遙測欄位 | 12 台共送出 60 筆；每台查最後一筆：2 個欄位都有，值和時間戳記相符（錄影那次沒有逐筆清點，`demo.py` 後來加上筆數檢查，2026-12-25 在 ThingsBoard 重跑：每台每個欄位 5 筆都在） |
| UNS 對照表 | 12 條主題 ↔ 12 個識別碼，一一對應；例：`demo/linea/sim_pump_a01/telemetry` |

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

---

<a id="english"></a>
# English

## Hands-on 04: an asset tree, and new devices that appear on their own

Shown with **ThingsBoard 4.4.2** (self-hosted, Docker). Simulated names and values, 127.0.0.1 only. The screenshots above follow the same step numbers.

0. **Prepare:** `Sim_Furnace_01`–`_03` (profile `Sim_Furnace`) are sending `temperature_c`, see Hands-on 03 step 0.
1. **Assets:** `DemoPlant` (site), `LineA`, `LineB` (lines).
2. **Relations**, direction *From*, type *Contains*: `DemoPlant` → `LineA`, `LineB`; `LineA` → `Sim_Furnace_01`, `_02`; `LineB` → `Sim_Furnace_03`. The wrong direction reverses the tree.
3. **Dashboard** `DemoPlant Overview`: *Entities table* with a *Relations query* alias (root `DemoPlant`, *From*, max level 2, filter *Contains* + *Device*). Extra `LineA`/`LineB` rows mean the filter is not limited to devices.
4. **Add `Sim_Furnace_04`**, relate it under `LineB`, send one value: a fourth row appears without editing the dashboard.
5. **Label vs. key:** a label changes only the display name. Sending `temp` instead of `temperature_c` creates a second key and splits the history.

## EP13 exercise (about 50 minutes)

> Topic names in the video (`demo/line-a/line-a-pump01`) are illustrative; the code uses `demo/linea/sim_pump_a01/telemetry`. Code comments are mostly in Vietnamese for now.

Organise 12 simulated devices into a tree and check that filters agree.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i13.json` and `data/i13_log.txt`.

**Steps**

1. Build DemoPlant with two lines and 12 simulated pumps.
   - Expected: Stable IDs with separate display names.
2. Place topics under a demo namespace by line and device.
   - Expected: A subscriber receives only the group it subscribed to.
3. Create line assets and relate devices from the mapping table.
   - Expected: ThingsBoard shows the right device count and hierarchy.
4. Give two devices the same display name but different IDs.
   - Expected: Navigation still selects the right device.
5. Change the line filter and check the mapping-table version.
   - Expected: Broker and asset tree agree where they should.

**Results shown in the video** (self-hosted ThingsBoard on one machine, one run on simulated data; not platform performance data)

| Check | Result |
|---|---|
| Device count | 12 in the source list, 12 on the platform, none missing or extra |
| Filter by line | Sim_LineA: 6 by relation, 6 by query; Sim_LineB: 6 by relation, 6 by query; no cross-line devices |
| Same display name "Pump 1" | Sim_Pump_A01 2.14 bar, Sim_Pump_B01 2.74 bar, kept apart |
| Telemetry keys | 60 records sent by 12 devices; the latest record of each device was checked: both keys present, value and timestamp match (the recorded run did not count every record; `demo.py` has since gained a count check; re-run on ThingsBoard on 2026-12-25, all 5 records per key per device were there) |
| UNS mapping | 12 topics ↔ 12 IDs, one to one; e.g. `demo/linea/sim_pump_a01/telemetry` |

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
