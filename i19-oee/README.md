# EP19 設備綜合效率（OEE）｜Overall equipment effectiveness (OEE)

影片 Video：即將上架 · [English below](#english)

> 模擬資料。程式註解目前多為越南文。Simulated data. Code comments are mostly in Vietnamese for now.

## 這一集的練習（約 30 分鐘）

用三個 PLC 訊號（RUN、總數、不良數）算一個模擬班次的 OEE，並看兩個常見的算錯方式。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
python demo.py
```

結果寫在 `data/i19.json` 和 `data/i19_log.txt`。

**步驟**

1. 用每秒一筆的 RUN 位元和計數器算可用率、表現率、品質率和 OEE。
   - 應該看到：計數器中途歸零也處理正確。
2. 用「良品數 × 標準週期 ÷ 計畫時間」驗算。
   - 應該看到：兩種算法的 OEE 一樣。
3. 同一班，只把「連續停 60 秒以上」才算停機。
   - 應該看到：短停機被算進表現率，A、P 改變，OEE 不變。
4. 故意犯兩個錯：計數器歸零沒處理、標準週期設錯。
   - 應該看到：看得出各自讓哪一個數字算錯。

**影片裡的計算結果**（模擬班次，固定亂數種子產生的假資料；不代表好或壞）

| 情境 | 實際運轉 | 總產量 / 不良品 | 可用率 | 效能 | 良率 | OEE |
|---|---|---|---|---|---|---|
| 基準（計畫 27,000 s、標準週期 6 s／件；長停機：故障 1,200 s、換模 1,500 s、待料 600 s；短暫停機 60 次共 997 s） | 22,703 s | 3,494 / 119 | 84.09% | 92.34% | 96.59% | 75.00% |
| 規則改成連續停 ≥ 60 秒才算停機 | 23,700 s | 3,494 / 119 | 87.78% | 88.46% | 96.59% | 75.00% |
| 陷阱一：計數器換批歸零沒處理（班末 − 班初） | 22,703 s | 1,684 / 54 | 84.09% | 44.51% | 96.79% | 36.22% |
| 陷阱二：標準週期誤設成 8 秒 | 22,703 s | 3,494 / 119 | 84.09% | 123.12% | 96.59% | 100.00% |

驗算：良品 3,375 × 6 s ÷ 27,000 s ＝ 75.00%。可用率 × 效能 ＝ 標準週期時間 × 總產量 ÷ 計畫生產時間，實際運轉時間剛好消掉，所以改停機規則 OEE 不變。換批歸零的正確做法：定時讀取計數器、累加增量，讀到的值變小就當作歸零、直接加上新值（歸零前 1,810 ＋ 歸零後 1,684 ＝ 3,494 件）；計數器溢位要另外處理。

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

<a id="english"></a>
## Exercise (about 30 minutes)

Compute OEE for a simulated shift from three PLC signals (RUN, total count, reject count) and see two common mistakes.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i19.json` and `data/i19_log.txt`.

**Steps**

1. Compute availability, performance, quality and OEE from 1-second RUN and counter data.
   - Expected: A counter reset mid-shift is handled correctly.
2. Cross-check with good count × ideal cycle time ÷ planned time.
   - Expected: Both calculations give the same OEE.
3. Same shift, but count a stop only if it lasts 60 s or more.
   - Expected: Short stops move into performance; A and P change, OEE does not.
4. Make two deliberate mistakes: ignore the counter reset; set the wrong ideal cycle time.
   - Expected: You can see which number each mistake distorts.

**Results shown in the video** (simulated shift generated with a fixed random seed; the numbers are not "good" or "bad")

| Case | Run time | Total / rejects | Availability | Performance | Quality | OEE |
|---|---|---|---|---|---|---|
| Baseline (planned 27,000 s, ideal cycle 6 s/piece; long stops: breakdown 1,200 s, changeover 1,500 s, waiting for material 600 s; 60 minor stops totalling 997 s) | 22,703 s | 3,494 / 119 | 84.09% | 92.34% | 96.59% | 75.00% |
| Rule changed: only stops ≥ 60 s count as downtime | 23,700 s | 3,494 / 119 | 87.78% | 88.46% | 96.59% | 75.00% |
| Pitfall 1: counter reset at batch change not handled (end − start) | 22,703 s | 1,684 / 54 | 84.09% | 44.51% | 96.79% | 36.22% |
| Pitfall 2: ideal cycle mistakenly set to 8 s | 22,703 s | 3,494 / 119 | 84.09% | 123.12% | 96.59% | 100.00% |

Check: good parts 3,375 × 6 s ÷ 27,000 s = 75.00%. Availability × Performance = ideal cycle time × total count ÷ planned time, so run time cancels out and the stop rule does not change OEE. Handling counter resets: read the counter periodically and sum the increments; when a reading drops, treat it as a reset and add the new value directly (1,810 before + 1,684 after = 3,494 pieces); counter overflow needs separate handling.

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
