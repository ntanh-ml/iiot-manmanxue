# EP15 OT 資安：憑證、加密和最小權限｜OT security: certificates, encryption, least privilege

影片 Video：即將上架 · [English below](#english)

> 模擬資料。程式註解目前多為越南文。Simulated data. Code comments are mostly in Vietnamese for now.

## 這一集的練習（約 55 分鐘）

用「允許」和「拒絕」的案例，分清身分驗證、傳輸加密和讀寫權限。

**執行**（在這個資料夾裡；共用環境見[上一層 README](../README.md)）：

```
python demo.py   # 會自動產生實驗用憑證（lab/，不進 git）並用 docker compose 啟動 broker
```

結果寫在 `data/i15.json` 和 `data/i15_log.txt`。

**步驟**

1. 為模擬主題準備發佈端和檢視帳號的角色表。
   - 應該看到：權限矩陣只有必要的權限。
2. 設定 MQTT TLS，用正確的信任鏈連 broker。
   - 應該看到：合法用戶端連得上、讀得到資料。
3. 用檢視帳號試著發佈一則訊息。
   - 應該看到：broker 拒絕，訂閱者看不到這則訊息。
4. OPC UA 用 SignAndEncrypt，比較信任和不信任的憑證。
   - 應該看到：只有符合政策的連線讀得到變數。
5. 記下結果和憑證到期日。
   - 應該看到：一張日後換憑證用的檢查表。

**影片裡的實測結果**（Mosquitto 2.0.23 與 asyncua，實驗室自簽憑證、本機模擬測試跑一次）

| 測試 | 結果 |
|---|---|
| MQTT：沒載入 CA／主機名稱不符／憑證過期 | 三種都連不上（`SSLCertVerificationError`） |
| MQTT：不加密 vs TLS | 不加密時看得到 `temperature_c` 和密碼；改走 TLS 都看不到 |
| MQTT：密碼錯 | `Not authorized`，連不上 |
| MQTT：有 ACL | 來源發佈 `Success`，看板收到 1 筆；看板發佈 `Not authorized`，其他訂閱者收到 0 筆 |
| MQTT：只留 TLS＋密碼，拿掉 ACL | 看板發佈 `Success`，其他訂閱者收到 1 筆 |
| MQTT：看板訂閱越權主題 | 回覆 `Granted QoS 1`，但收到 0 筆；監控帳號收到 1 筆 |
| OPC UA 端點 | `SignAndEncrypt · Basic256Sha256` |
| OPC UA：未啟用安全設定的用戶端 | `No matching endpoints`，找不到相符端點 |
| OPC UA：憑證不在信任清單 | `BadCertificateUntrusted`，建立連線時就擋下 |
| OPC UA：看板角色 | 讀到 850.2 °C；寫入 `BadUserAccessDenied` |
| OPC UA：工程師角色 | 讀到 850.2 °C；寫入成功（asyncua 的角色範例，不是所有 OPC UA 伺服器都一樣） |

只在自己電腦上的隔離實驗環境執行（127.0.0.1 或 Docker 內部網路）；不要未經核准把生產設備接上企業網路或網際網路。資料和設備名稱全部是模擬的。

<a id="english"></a>
## Exercise (about 55 minutes)

Use allowed and denied cases to separate identity, transport encryption and read/write permissions.

**Run** in this folder (shared setup: [top-level README](../README.md)) — see the commands above. Results are written to `data/i15.json` and `data/i15_log.txt`.

**Steps**

1. Prepare a role table for the publisher and a viewer account.
   - Expected: The permission matrix holds only what is needed.
2. Set up MQTT over TLS and connect with the right trust chain.
   - Expected: A valid client connects and reads samples.
3. Try to publish with the viewer account.
   - Expected: The broker denies it and subscribers never see it.
4. Use OPC UA SignAndEncrypt and compare trusted and untrusted certificates.
   - Expected: Only the policy-compliant connection reads the variable.
5. Record results and certificate expiry dates.
   - Expected: A checklist for future certificate renewal.

**Results shown in the video** (Mosquitto 2.0.23 and asyncua, self-signed lab certificates, one local simulated run)

| Test | Result |
|---|---|
| MQTT: CA not loaded / host name mismatch / expired certificate | All three fail to connect (`SSLCertVerificationError`) |
| MQTT: no encryption vs TLS | Without encryption `temperature_c` and the password are visible; over TLS neither is |
| MQTT: wrong password | `Not authorized`, no connection |
| MQTT: with ACL | Source publish `Success`, dashboard receives 1; dashboard publish `Not authorized`, other subscribers receive 0 |
| MQTT: TLS + password only, ACL removed | Dashboard publish `Success`, other subscribers receive 1 |
| MQTT: dashboard subscribes to a topic it may not read | Reply `Granted QoS 1`, but 0 messages arrive; the monitor account receives 1 |
| OPC UA endpoint | `SignAndEncrypt · Basic256Sha256` |
| OPC UA: client without security | `No matching endpoints` |
| OPC UA: certificate not in the trust list | `BadCertificateUntrusted`, rejected while connecting |
| OPC UA: dashboard role | Reads 850.2 °C; write `BadUserAccessDenied` |
| OPC UA: engineer role | Reads 850.2 °C; write succeeds (asyncua's example roles, not universal to OPC UA servers) |

Run only in an isolated lab on your own computer (127.0.0.1 or internal Docker networks); never connect production equipment to a corporate network or the internet without approval. All data and device names are simulated.
