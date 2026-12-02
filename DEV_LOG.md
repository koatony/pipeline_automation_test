# 開發日誌 (Development Log)

---

## 2026-11-23

### 🎯 今日產出與架構梳理
1. **Pipeline 變更追蹤閉環分析**：
   - 梳理了多 Agent 系統中 `brief.py` 與 `changelog.py` 的協作關係與生命週期。
   - 確認資料存儲機制：基於 Append-only 的本機 `changelog/<schedule>.jsonl`，確保稽核紀錄不可篡改且版本控管友好。

2. **工具呼叫時機與權限劃分確認**：
   - **`brief.py`**（各 Agent 開始工作的第一步 / Step 1 載入）：作為情資門面（Facade），依角色（verify/doc/coder/test）過濾並餵入必要背景，避免 Context Window 被無關歷史撐爆，並防止 test-agent 看到實作細節。
   - **`changelog.py`**（各 Agent 修改完成的最後一步 / 完成檢查前寫入）：作為唯一寫入入口，提供原子性批次寫入（All-or-Nothing）、嚴格欄位檢查與系統自動時間戳。

---

### 💡 核心架構洞察與問題識別（Code Smell）
- **工具層與資料層混雜**：
  - 現行所有腳本皆放在 `tools/` 目錄，`changelog.py` 同時扮演「給 Agent 呼叫的 CLI 入口」與「被 `brief.py` 匯入的 Library（`from changelog import read`）」。
  - 造成 CLI 與核心資料讀寫邏輯耦合，工具間出現依賴纏繞。

---

### 🚀 後續重構計畫（方案 A：保持外部契約，內部邏輯分層）
- **目標**：在不影響現有 Agent Prompt 與 Pipeline 指令的前提下完成代碼解耦。
- **具體步驟**：
  1. 新增 `core/` 或 `lib/` 目錄，抽取純 Python 資料存取與校驗邏輯（如 `changelog_repo.py`）。
  2. 將 `tools/changelog.py` 退化為純 CLI Wrapper（只負責 `argparse` 並委派底層）。
  3. 將 `tools/brief.py` 的匯入依賴改為指向 `core/`，實現依賴單向化。

---

## 2026-11-24

### 🎯 今日產出與重構落地（方案 A 完成）
1. **完成 `changelog` 模組分層解耦**：
   - 建立 [core/changelog_repo.py](file:///home/wmlab/metaya_api/metaya-taxbot/taxbot_api/TaxRAG/pipeline_automation_test/core/changelog_repo.py)：抽出核心的資料存取函式（`read_changelog`）、規格防呆校驗（`check_item`）與原子寫入（`append_entries`）。
   - 重構 [tools/changelog.py](file:///home/wmlab/metaya_api/metaya-taxbot/taxbot_api/TaxRAG/pipeline_automation_test/tools/changelog.py)：轉為純粹的 CLI Wrapper，負責命令列參數解析（`argparse`）與 stdout 輸出，並精簡掉未使用的 `--file` 參數。
   - 重構 [tools/brief.py](file:///home/wmlab/metaya_api/metaya-taxbot/taxbot_api/TaxRAG/pipeline_automation_test/tools/brief.py)：消除「工具匯入工具」的耦合，改由 `core.changelog_repo` 匯入，實現依賴單向化。

2. **驗證相容性**：
   - 實跑 `tools/changelog.py show schedule_b` 與 `tools/brief.py schedule_b --for coder`，確認既有 Agent 指令完全不受影響，無痛相容。

---

### 💡 核心架構解析與提煉（面試 / 報告談資）
1. **單向唯寫（Append-Only）與不可篡改性**：
   - 僅提供 `add` 操作，杜絕 Agent 竄改審查記錄，確保變更追蹤鏈（Audit Trail）的真實性。
2. **系統強制派發（System-Stamping）**：
   - 時間戳（ISO 8601）與序號（`seq`）由系統自動計算與蓋章，Agent 僅負責變更領域內容，防止 LLM 時序幻覺與跳號。
3. **全有全無交易性（Transactional All-or-Nothing）**：
   - 預先驗證所有改動項目，任一筆格式不合規立即終止寫入，避免檔案落入半髒資料狀態。
4. **面向 LLM 的批量錯誤回饋（Batch Error Reporting）**：
   - 一次性回傳所有驗證錯誤，取代傳統逐一拋錯模式，有效將 Agent 的錯誤修復收斂在單一輪次，大幅降低 Token 與時間開銷。
5. **與 Bash 運算子聯鎖（Circuit Breaker）**：
   - `changelog.py` 拋出 Non-zero exit code，配合 Prompt 中的 `&& check.py`，強制 Agent 在 log 記錄失敗時無法偷步執行檢查。

---


---

## 2026-11-24（補充：系統底層與並發面試速記）

### 🎯 AI Agent 工程師高頻核心考題與架構速記

#### 一、 核心架構總覽（一句話秒殺基本題）

| 維度 | Process (subprocess / multiprocessing) | Thread (threading) | Coroutine (asyncio) |
|---|---|---|---|
| **排程與管理** | OS 核心管理（資源分配單位） | OS 核心排程器管理（CPU 時間片最小單位） | Python Event Loop 自行排程（使用者空間） |
| **記憶體隔離** | 完全獨立（獨立 Heap + 獨立 Stack） | 共用 Heap、全域變數、FD；獨立 Stack | 共用同一個 Thread 的所有記憶體 |
| **切換成本** | 極高（需切換 Page Table、清空 TLB 快取） | 中等（需切換 CPU 暫存器、PC、Stack） | 極低（純函數狀態切換，無 OS 介入） |
| **Python 多核能力** | 真正多核平行（各自有獨立 GIL） | 受限於 GIL（僅 I/O 等待或呼叫釋放 GIL 的 C 套件可並發） | 單執行緒高並發（適合海量 I/O） |
| **Agent 實戰場景** | 安全沙盒（執行 AI 生成的 Code）、本地 MCP Server、重度 PDF 解析 | 相容舊版同步套件（如 requests、同步 DB Driver） | 主力架構：平行呼叫 LLM API、RAG 向量檢索、平行 Tool Calling |

---

#### 二、 面試高頻 6 題與標準回答思路

##### Q1：為什麼 AI Agent 系統首選 asyncio 而不是 multithreading？
- **核心破題**：Agent 的瓶頸在 I/O 等待（等 LLM 吐字、等向量資料庫、等外部 API），不在本地 CPU 計算。
- **關鍵論點**：
  1. `asyncio` 在單一 Thread 內透過 `await` 主動讓出控制權，遇到 I/O 就切換去處理下一個 Tool Call 或使用者請求。
  2. 省去了 OS 建立 Thread 的記憶體開銷與 Context Switch（上下文切換）成本，單機就能輕鬆撐起數千個併發連線。
  3. 遇到沒有支援 async 的舊版同步套件時，再用 `await asyncio.to_thread()` 丟進背景執行緒池，避免卡死主 Event Loop。

##### Q2：在 Agent 裡執行 AI 寫出來的程式碼（Code Interpreter）或啟動本地工具，為什麼要用 subprocess 而不是直接 exec() 或開 Thread？
- **核心破題**：為了記憶體隔離（Memory Isolation）與故障容錯。
- **關鍵論點**：
  1. Thread 與主程式共享同一塊 Heap 與全域變數，若直接 `exec()` 或開 Thread 跑 AI 生成的程式碼，AI 可能讀到環境變數裡的 API Key，或因為底層錯誤（如 Segfault / 記憶體爆掉 / 呼叫 `sys.exit()`）把整個 Agent 服務拖垮。
  2. `subprocess` 會向 OS 申請全新的獨立 Process（獨立 Heap 與 Stack），兩邊只能透過 stdin/stdout 管線溝通，且能精準設定 timeout 強制 `kill()` 掉無窮迴圈，完全不影響主服務穩定性。

##### Q3：Python 的區域變數在記憶體裡放哪裡？多執行緒下安全嗎？
- **核心破題**：Python 中「一切皆物件，本體全放 Heap，Stack 只放指標（Reference）」。
- **關鍵論點**：
  1. 在函數裡建立 `data = {"role": "user"}` 時，字典本體建在共享的 Heap 上，該 Thread 的 Stack 只存變數名稱與記憶體位址。
  2. 只要沒把這個變數傳給其他 Thread，別的 Thread 拿不到位址就是安全的；但一旦當成參數傳給別的 Thread，雙方拿的是同一個記憶體位址，同時修改就會發生 Race Condition。
  3. **加分延伸**：在 asyncio 多人並發的 Agent 服務中，要隔離每個 Request 的對話狀態或 trace_id，應使用 `contextvars`（非同步版的 Thread-Local），避免不同使用者的狀態互相污染。

##### Q4：Python 有 GIL（全域直譯器鎖），為什麼還是會發生 Data Race（資料競爭）？
- **核心破題**：GIL 保護的是「單一 Bytecode 指令」不被打斷，不是保護「一整行 Python 程式碼」的原子性（Atomicity）。
- **關鍵論點**：
  1. 像 `count += 1` 或讀取字典後修改再寫回，在 Python 底層會被拆成「讀取 -> 計算 -> 寫入」多個 Bytecode 指令。
  2. Thread A 剛讀完舊值還沒寫入時，GIL 時間片到了切換給 Thread B，B 寫入後切回 A，A 就會用舊值覆蓋掉 B 的結果。
  3. **解法**：多執行緒共享狀態必須加 `threading.Lock()`，或改用訊息佇列（`queue.Queue` / `asyncio.Queue`）傳遞資料取代共享記憶體。

##### Q5：如果 Agent 流程中真的有重度 CPU 運算（例如本地解析超大 PDF、複雜正則切分），怎麼避免卡死整個服務？
- **核心破題**：不能直接放在 asyncio 裡跑，也不能只開 threading（會被 GIL 卡死單核），必須交給 ProcessPool。
- **關鍵論點**：
  1. 透過 `await loop.run_in_executor(ProcessPoolExecutor(), heavy_cpu_task)`，把重運算丟給獨立的 Worker Process。
  2. 每個 Process 有自己獨立的 GIL，能真正吃滿多顆 CPU 核心平行運算，同時讓主 Event Loop 繼續順暢回應其他使用者的串流（Streaming）輸出。

##### Q6：（進階加分題）Python 與 C++ 在記憶體與多執行緒設計上有什麼核心差異？
- **核心破題**：Python 是「預設全放 Heap + 指標語意」；現代 C++ 是「優先放 Stack + 值語意（Value Semantics）與 RAII」。
- **關鍵論點**：
  1. C++ 預設把區域物件直接塞進 Stack，函數結束立刻釋放，不需要 GC；且傳參數預設複製（Copy），天然隔離。
  2. 雖然 OS 規定兩者都是「Stack 獨立、Heap 共享」，但 C++ 允許將 Stack 變數的記憶體位址（Reference/Pointer）傳給其他 Thread，若生命週期沒管好會造成懸空指標或未定義行為（Undefined Behavior），這也是為什麼 AI 推論引擎底層用 C++ 追求極致效能，上層則用 Python 處理高並發 I/O 調度。

---

#### 三、 面試回答萬用公式（遇到場景題直接套用）

> **問題情境**：「如果讓你設計一個支援多人同時線上、具備多工具調用（Tool Calling）與程式碼執行能力的 Agent 後端，你會怎麼設計並發架構？」

**標準三層架構回答法**：
1. **外層 I/O 排程（asyncio）**：
   網路與多工具調用全用 `asyncio`（`asyncio.gather`），因為等待 LLM 和 API 屬於純 I/O 密集任務，單執行緒事件迴圈吞吐量最高；並搭配 `contextvars` 隔離每個使用者的 Session 狀態與 Trace ID。
2. **相容層（Worker Thread）**：
   遇到舊版同步 SDK 時，用 `asyncio.to_thread()` 丟入執行緒池，防止阻塞主 Event Loop。
3. **隔離與重運算層（Process Isolation）**：
   遇到 AI 生成程式碼執行（Sandbox）或重度本地文件解析時，用 `asyncio.create_subprocess_exec` 或 `ProcessPoolExecutor` 開啟獨立 Process，利用作業系統層級的獨立 Heap/Stack 隔離記憶體風險，並徹底繞過 GIL 限制。

---
