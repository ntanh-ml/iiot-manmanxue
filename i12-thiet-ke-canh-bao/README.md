# EP12 告警設計｜實作 03：爐子總覽和雙門檻警報，一步一步設定

影片 Video：即將上架 · [English below](#english)

這個資料夾給兩支影片用：

- **實作 03**（下面的步驟）：在 ThingsBoard 做一張爐子總覽，再設定「高溫」警報。
- **[EP12 的練習](#ep12)**：`demo.py` 用同一段資料比較單一門檻和雙門檻。

> 以 **ThingsBoard 4.4.2**（自架，Docker）和 Windows PowerShell 5.1 為例，新版畫面可能不同。裝置名稱和數值都是模擬的，只在自己電腦的 127.0.0.1 操作。
> 870 °C / 860 °C 是練習用的設定，實際設備的門檻要另外評估。
> 截圖是實際操作時的畫面，橘框標出要按的地方。

> **先說清楚哪些還沒實測**
> - 截圖那一次操作，警報條件的「值」沒有填進去，停在預設的 **0**。所以三台爐子都跳出警報，也沒有解除。
> - 2026-12-25 用 API 建立同樣的規則，配合 `sim_furnaces.py` 補跑了一次：`Sim_Furnace_01` 第一次超過 870 °C 後 29.8 秒建立警報，另外兩台沒有；確認後在 865 °C 警報還在，降到 860 °C 以下就自動解除。這次沒有操作介面，所以第 5–7 步的「應該看到」還沒有對應的截圖。
> - 要小心：同一次測試裡，3 筆超過 870 °C 就停止送資料的爐子，約 30 秒後也建立了警報。資料中斷要另外檢查。
> - 第 4 步的「按一下資料列時」表單和點進去的結果，也還沒有實測和截圖。
> - 相近的證據：本資料夾的 `demo.py` 在同一版 ThingsBoard 用另一組數字跑過（超過 80 連續 30 秒才建立、低於 75 才解除），警報在第一次超過門檻後 31 秒建立，降到 75 以下後解除。

## 你會做到

三台模擬爐 `Sim_Furnace_01–03` → 一張儀表板 `Furnace Overview`（裝置表、數值卡、溫度圖、單台細節頁）→ 一條「高溫」警報規則：連續 30 秒超過門檻才建立，降到較低的門檻才解除。

## 0. 準備三台模擬爐

先做完[實作 01](../i04-mqtt/README.md)：ThingsBoard 在 `http://127.0.0.1:8090`，已經有 `Sim_Furnace_01`。

1. 左側 **裝置設定檔** → **新增裝置設定檔** → 名稱 `Sim_Furnace`。
2. 打開 `Sim_Furnace_01` → 按鉛筆編輯 → **裝置設定檔** 改成 `Sim_Furnace` → 儲存。
3. 再新增 `Sim_Furnace_02`、`Sim_Furnace_03`，設定檔都選 `Sim_Furnace`，各自複製存取權杖。
4. 在這個資料夾啟動模擬程式：

```powershell
pip install paho-mqtt==2.2.0
$env:TB_TOKEN_01 = '<Sim_Furnace_01 的權杖>'
$env:TB_TOKEN_02 = '<Sim_Furnace_02 的權杖>'
$env:TB_TOKEN_03 = '<Sim_Furnace_03 的權杖>'
python sim_furnaces.py
```

權杖只放環境變數，不要寫進檔案。這個視窗先不要關，後面要在裡面打字改變溫度。

**應該看到**：終端機印出三台「已連線」；裝置清單三台的設定檔都是 `Sim_Furnace`、狀態 **活躍**。

![三台模擬爐都活躍](img/01_three_devices.png)

打開任一台的 **最新遙測**，`temperature_c` 在 851.5 °C 附近更新。

![Sim_Furnace_01 的最新遙測](img/02_telemetry.png)

**如果不行**：`缺少環境變數` → 權杖要在同一個視窗設定；`連線被拒` → 權杖不是這一台的；`連不到 127.0.0.1:1884` → ThingsBoard 沒啟動。

## 1. 建立空白儀表板

左側 **監控 → 儀表板** → 右上 **新增儀表板** → 再選建立新的 → **標題** 填 `Furnace Overview` → **新增**。

![建立 Furnace Overview](img/03_new_dashboard.png)

**應該看到**：一張空白儀表板，而且**直接進入編輯模式**。之後要改，再按「編輯模式」。常用的三個按鈕：**新增小工具**、**別名**、**儲存**。

![空白儀表板的編輯模式](img/04_empty_dashboard.png)

## 2. 裝置表：用「裝置類型」列出所有爐子

1. 按 **別名 → 新增別名**：名稱 `Furnaces`，**篩選器類型** 選「裝置類型」，**裝置類型** 選 `Sim_Furnace` → **新增 → 儲存**。

   ![別名 Furnaces](img/05_alias_furnaces.png)

2. **新增小工具 → 所有小工具**，搜尋 `Entities table`，點它。

   ![搜尋 Entities table](img/06_entities_table.png)

3. 資料來源切到 **實體別名**，選 `Furnaces` → **新增欄**，鍵選 `temperature_c`，單位填 `°C` → **新增**。

   ![加上溫度欄位和單位](img/07_temperature_column.png)

**應該看到**：表格自動列出三台爐子。

![裝置表列出三台爐子](img/08_table_result.png)

**只有一列**：別名選成了「單一實體」。

## 3. 數值卡和溫度圖

1. 再建一個別名 `Furnace 01`：**單一實體 → 裝置 → `Sim_Furnace_01`**。數值卡只看一台，所以要另外建。

   ![別名 Furnace 01](img/09_alias_single.png)

2. 新增 **Value card**，實體別名選 `Furnace 01`。**資料鍵** 預設是別的鍵，刪掉它，換成 `temperature_c`。

   ![數值卡的資料鍵](img/10_value_card_key.png)

3. 新增 **Time series chart**，實體別名選 `Furnaces`，鍵一樣換成 `temperature_c`，單位 `°C`。

   ![溫度圖的資料鍵](img/11_chart_key.png)

4. 按 **儲存**。

**應該看到**：總覽有裝置表、數值卡，還有每台一條線的溫度圖。

![Furnace Overview 總覽](img/12_overview.png)

**圖是空的**：先看資料來源是不是選錯別名，再看鍵名有沒有打錯。

## 4. 點一列，看那台爐子的細節

1. 進入編輯模式 → 左上 **狀態** → **＋**。

   ![管理儀表板狀態](img/13_states.png)

2. 名稱 `Furnace detail`，狀態識別碼 `furnace_detail` → **新增 → 儲存**。

   ![新增狀態 Furnace detail](img/14_add_state.png)

3. 新增別名 `Selected furnace`，篩選器類型選 **來自儀表板狀態的實體**：點到哪一台，就顯示哪一台。

   ![別名 Selected furnace](img/15_alias_state.png)

4. 左上切到 `furnace_detail` 狀態，加一張 **Time series chart**，別名用 `Selected furnace`，鍵 `temperature_c`。這時圖上寫「小工具無資料可顯示」是正常的，因為還沒有選到任何一台。
5. 切回主畫面，編輯裝置表 → 下方 **操作 → 新增操作** → 跳出操作清單 → 按 **＋**。

   ![裝置表的操作清單](img/16_table_actions.png)

6. 操作來源選 **按一下資料列時**，動作選 **前往新的儀表板狀態**，目標 `Furnace detail` → 存檔。（這個表單沒有截圖）

**應該看到**（還沒實測）：點 `Sim_Furnace_02` 那一列，畫面切到它的細節頁。

**如果不行**：點了沒反應 → 忘了設定操作；點哪一列都是同一台 → 細節頁的圖還在用固定裝置的別名。

## 5. 警報規則：兩條線，加三十秒

1. 左側 **裝置設定檔** → 打開 `Sim_Furnace`。規則寫在設定檔裡，所有用它的爐子都會套用。

   ![裝置設定檔清單](img/17_profiles.png)

2. **警報規則** 分頁 → **＋** → 建立新警報規則。

   ![警報規則分頁](img/18_alarm_rules_tab.png)

3. **警報類型** 填 `高溫`。**新增參數**：目前實體、最新遙測、鍵 `temperature_c`、參數名稱 `temp`。

   ![參數 temp 對應 temperature_c](img/19_parameter.png)

4. **新增觸發條件** → 嚴重程度選 **重要** → 按 **新增條件**。

   ![嚴重程度和新增條件](img/20_trigger_severity.png)

5. **新增參數篩選器**：參數 `temp`，值型別從「字串」改成 **數值**，操作選 **大於**，**值** 填 `870` → **新增**。

   > ⚠️ 「值」預設是 0，一定要改。按儲存之前，先看「篩選器預覽」是不是寫 `temp 大於 870`。截圖那一次就是漏了這裡。

6. 往下捲，**類型** 選 **持續時間**，填 30 秒 → **儲存**。

   ![持續時間 30 秒](img/21_duration.png)

7. **新增清除條件** → 一樣的做法：`temp` **小於** `860`，類型用「簡單」。
8. 按 **新增** 存檔。

**應該看到**：清單多一條「高溫」，清除條件有打勾。

![警報規則已存好](img/22_rule_saved.png)

中間這 10 °C 就是 EP12 說的遲滯。如果建立和解除用同一個數字，溫度在門檻附近一抖，警報就會一直跳。

## 6. 讓溫度衝過門檻

1. 回到 `Furnace Overview`，編輯模式 → 新增 **Alarms table**，實體別名選 `Furnaces` → **新增 → 儲存**。

   ![新增警報表](img/23_alarms_table.png)

   ![加上警報表的總覽](img/24_dashboard_final.png)

   四個小工具疊成一欄會很長，把警報表拖到右邊，才能同時看到溫度和警報。

2. 在跑 `sim_furnaces.py` 的視窗輸入 `up` 再按 Enter。`Sim_Furnace_01` 每秒最多升 2 °C，升到 876 °C 左右停住，另外兩台不變。

**應該看到**：剛超過時警報表還是空的；連續超過 30 秒後，出現一筆 `Sim_Furnace_01` 的「高溫」警報，狀態是「未清除、未確認」。

**三台都跳警報**：條件的「值」還是 0，回第 5 步檢查篩選器預覽。

## 7. 按了確認，警報還在

1. 在警報那一列按 ✓（確認）→ 跳出「確認警報」→ **是**。

   ![確認警報視窗](img/25_acknowledge.png)

**應該看到**：狀態從「未清除、未確認」變成「未清除、已確認」。確認只代表有人看過，不代表設備恢復。

下圖第一列已按過確認，另外兩列還沒有。會有三列，是因為那一次的門檻是 0；照這裡的 870 設定，應該只有 `Sim_Furnace_01` 一列。

![按下確認後，第一列變成已確認](img/26_acknowledged.png)

2. 在模擬程式輸入 `mid`，溫度降到 865 °C 左右，夾在兩條線中間；再輸入 `down`，降到 855 °C 左右。

**應該看到**

| 輸入 | 溫度 | 警報 |
|---|---|---|
| `mid` | 約 865 °C | 還在，這就是遲滯的效果 |
| `down` | 約 855 °C | 自動解除，變成「已清除、已確認」 |

`base` 回到 851.5 °C，`q` 結束程式。

## 警報沒出現，照這個順序查

1. **最新遙測**：`temperature_c` 有沒有真的超過 870？
2. **裝置設定檔**：這台爐子用的是不是 `Sim_Furnace`？
3. **警報規則**：鍵名、值、持續時間對不對？

4.4.2 的這種警報規則不用改規則鏈：截圖那一次，預設的根規則鏈沒有動過，警報照樣會跳。

## 沒有截圖的部分

- 第 0 步：建立設定檔和三台裝置（錄影時用程式先建好）、終端機。
- 第 4 步：「按一下資料列時」的表單，還有點進去的細節頁。
- 第 5 步：填入 870 / 860 的條件畫面。
- 第 6、7 步：只有一筆警報的畫面、865 °C 時警報還在、解除後的狀態。

---

<a id="ep12"></a>
## EP12 的練習（約 50 分鐘）

> 缺資料的規則只寫在條件表，影片那次的 `demo.py` 沒有測到（延遲告警在第 231 秒就建立，缺資料是第 240 秒才開始）。要小心：依 ThingsBoard 4.4.2 的[原始碼](https://github.com/thingsboard/thingsboard/blob/v4.4.2/rule-engine/rule-engine-components/src/main/java/org/thingsboard/rule/engine/profile/AlarmRuleState.java)，Device Profile 節點用時間相減算持續時間，**沒有資料的那一段也會算進去**。2026-12-25 另外試了兩次（模擬設備，門檻 80 °C、持續 30 秒）：每秒送 85 °C 的，約 30 秒後告警；只送 3 筆 85 °C 就停的，79 和 84 秒後也告警了；3 筆之後回到 70 °C 的，180 秒內沒有告警。所以要另外檢查資料有沒有中斷。程式註解目前多為越南文。

用同一段模擬資料比較「單一門檻」和「有遲滯、有延遲」的告警。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
python demo.py   # 需先啟動 ../tb
```

要用 `tb/docker-compose.yml` 開頭註解裡的 `curl` 指令載入示範資料（示範租戶帳號），`demo.py` 才能登入。

結果寫在 `data/i12.json` 和 `data/i12_log.txt`。

**步驟**

1. 看結果前先訂好兩個門檻和「連續 30 秒」的條件。
   - 應該看到：條件表寫明單位、時間和缺資料時怎麼處理。
2. 建兩條 rule chain，送同一段在門檻附近抖動的資料。
   - 應該看到：每條都有建立／解除告警的時間紀錄。
3. 再送一段短暫超過門檻和一段持續超過門檻。
   - 應該看到：比較偵測時間、延遲和漏掉的情況。
4. 模擬一段缺資料，再試著確認正在作用的告警。
   - 應該看到：「缺資料」和「已恢復」是不同狀態；確認不等於解除。
5. 統計兩條的告警次數和延遲。
   - 應該看到：同一份資料的計數表和設定的限制。

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

---

<a id="english"></a>
# English

## Hands-on 03: furnace overview dashboard and a two-threshold alarm

Shown with **ThingsBoard 4.4.2** (self-hosted, Docker). Simulated names and values, 127.0.0.1 only. 870 °C / 860 °C are practice settings, not recommendations for real equipment.

**Not verified yet:** during the recorded session the threshold field stayed at its default **0**, so all three furnaces raised an alarm and none cleared. On 2026-12-25 the same 870/860 °C rule was created through the API and run with `sim_furnaces.py`: the alarm for `Sim_Furnace_01` was created 29.8 s after the first reading above 870 °C, the other two raised none, it stayed active at 865 °C after being acknowledged, and it cleared below 860 °C. Watch out: in the same run, a furnace that sent three readings above 870 °C and then went silent also raised the alarm after about 30 s, so check for missing data separately. The *On row click* action form and its result have still not been run. Related evidence: `demo.py` ran a 30-second duration rule with a separate clear threshold (80/75) on the same ThingsBoard version; the alarm was created 31 s after the first exceedance and cleared below 75.

0. **Prepare** profile `Sim_Furnace` and devices `Sim_Furnace_01`–`_03`, put the tokens in `TB_TOKEN_01`–`TB_TOKEN_03`, run `python sim_furnaces.py`.
1. **Dashboard** `Furnace Overview` (opens in edit mode).
2. **Entities table** with a *Device type* alias `Furnaces`, column `temperature_c` in °C.
3. **Value card** (single-entity alias) and **Time series chart**; replace the default data key with `temperature_c`; *Save*.
4. **Detail state** `Furnace detail`, chart alias *Entity from dashboard state*, and an *On row click* action on the table.
5. **Alarm rule** on the profile: argument `temp` = latest `temperature_c`, value type *Numeric*, greater than 870 with a *Duration* of 30 s; clear condition less than 860. Check the filter preview before saving: the value defaults to 0.
6. **Alarms table**, then type `up` in the simulator window.
7. **Acknowledge:** the alarm becomes acknowledged but stays active. `mid` (865 °C) should keep it, `down` (855 °C) should clear it.

## EP12 exercise (about 50 minutes)

> The missing-data rule is only part of the condition sheet; the `demo.py` run in the video did not exercise it (the delayed alarm was raised at 231 s, before the gap started at 240 s). Be careful: according to the ThingsBoard 4.4.2 source code (`AlarmRuleState.java`), the Device Profile node computes duration by subtracting times, so **a period without data also counts**. We tried it twice on 2026-12-25 with simulated devices (80 °C threshold held for 30 s): a device sending 85 °C every second raised the alarm after about 30 s; a device that sent three 85 °C samples and then went silent still raised it, after 79 s and 84 s; one that dropped back to 70 °C raised nothing within 180 s. Check for stale data separately. Code comments are mostly in Vietnamese for now.

Compare a fixed-threshold alarm with a hysteresis/on-delay alarm on the same simulated stream.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i12.json` and `data/i12_log.txt`.

**Steps**

1. Fix two thresholds and a 30-second on-delay before looking at results.
   - Expected: A condition sheet with units, timing and a missing-data policy.
2. Create two rule chains and replay the same noisy series around the threshold.
   - Expected: Each chain logs alarm creation/clearing over time.
3. Add a brief and a sustained exceedance.
   - Expected: Compare detection time, delay and missed cases.
4. Simulate a data gap, then acknowledge an active alarm.
   - Expected: "Missing data" differs from "cleared"; acknowledging does not clear.
5. Count alarms and delays for both chains.
   - Expected: A count table on the same data, with the configuration limits.

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
