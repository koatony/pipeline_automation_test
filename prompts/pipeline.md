# 流程說明（給負責串流程的人或框架）

這份文件描述各階段的順序、每個角色能看到什麼、什麼時候停。各 agent 的行為寫在各自的規格裡，這裡只管怎麼串。確定性的檢查都是 `tools/` 裡的腳本，不靠 LLM。

所有路徑以 `pipeline_automation_test/` 為根目錄；指令從 TaxRAG 根目錄執行，工具路徑是 `pipeline_automation_test/tools/<名稱>.py`。

## 角色與產出

| 角色 | 規格 | 依據 | 產出 |
|---|---|---|---|
| doc-agent | `prompts/doc_agent.md` | IRS 來源文件 | `docs/how_to_fill_forms_docs/<schedule>/` 的草稿、schema、常數表 |
| coder-agent | `prompts/coder_agent.md` | 草稿 | 五個程式檔、`tax_rules/`、`feedback/<schedule>/ambiguities.json` |
| test-agent | `prompts/test_agent.md` | IRS 來源文件 | `test_cases/<schedule>/cases.json` |
| verify-agent | `prompts/verify_agent.md` | 全部（只讀） | `verify_reports/<schedule>/` 的報告與退件檔 |

`schema_v1.json` 是草稿的唯一正本。`draft_v1.md` 由工具從它產生，只給人看，任何 agent 都不讀、不改。

## 誰可以看什麼（必須由串流程的一方強制，不能只靠提示）

| | 來源文件 | 草稿 | 程式 | 測試題 | 驗證報告 |
|---|---|---|---|---|---|
| doc-agent | 可 | 自己的 | 不可 | 不可 | 只有 `handoff_doc_agent.json` |
| coder-agent | 不可 | 可 | 自己的 | 不可 | 只有 `handoff_coder_agent.json` |
| test-agent | 可 | 不可（只有 `interface.json`） | 不可 | 自己的 | 只有 `handoff_test_agent.json` |
| verify-agent | 可 | 可 | 可 | 可 | 自己的 |

使用者對某張表的決定寫在 `decisions/<schedule>.md`，只給 doc-agent 讀（verify-agent 也可讀）。

所有表共用的輸入格式通則寫在 `prompts/input_conventions.md`（空值、型別、數字寫法、清單元素、金額精度），只有使用者可以修改。doc-agent、coder、verify-agent 都讀它。coder 遇到通則沒涵蓋的格式問題時記成 `category: "format"` 的歧義，verify-agent 把它列為 `convention_gap` 交給使用者，不擋流程。

草稿的 `version` 是範圍版本，只由使用者決定更換；`revision` 是在這個範圍內被修改的次數，由 doc-agent 每次改動時加 1。coder 在歧義紀錄裡寫明自己跟的是哪個 revision，verify-agent 發現程式落後時直接退回 coder。

每個角色開始時用 `brief.py <schedule> --for <角色>` 一次取得它可以看的背景（狀態、使用者決定、退件、相關改動紀錄）；test-agent 的版本只含它自己的紀錄。舊專案裡同一張表的檔案，任何角色都不可以讀。

## 工具

| 工具 | 用途 |
|---|---|
| `extract_sources.py <schedule>` | 把 `sources/<schedule>/` 的 PDF 轉成純文字（`text/` 子資料夾，含頁碼標記與 `INDEX.txt`）。新增或更換來源文件後要重跑。agent 一律讀純文字。 |
| `check.py <schedule> --stage doc\|code\|tests\|all` | 一個指令跑完該階段的全部檢查，輸出精簡摘要。各 agent 的關卡都用它。 |
| `schema.py <schedule> list\|show\|find\|top\|put\|delete\|set\|bump` | 逐條讀寫 `schema_v1.json`，讓 agent 不用整份讀進來。 |
| `render_draft.py <schedule>` | 從 schema 產生給人看的 `draft_v1.md`（`check.py` 會自動呼叫）。 |
| `brief.py <schedule> --for verify\|doc\|coder\|test` | 一次印出該角色開始工作需要的背景，取代分開查狀態、決定、改動紀錄、歧義、上一輪報告、退件。 |
| `lint_schema.py <schedule>` | 檢查草稿結構、依賴、範例覆蓋率。加 `--constants` 另外檢查常數資料檔。由 `check.py` 呼叫，agent 不直接跑。 |
| `export_interface.py <schedule>` | 從 schema 匯出不含規則的輸入輸出清單，給 test-agent。由 `check.py` 呼叫。 |
| `run_tests.py <schedule>` | 跑獨立測試題。`--examples` 跑草稿範例；`--lint-only` 只檢查題目格式。 |
| `coverage.py <schedule>` | 讀 schema、測試題和 `test_run.json`，列出沒有測試題覆蓋到的規則，寫進 `coverage.json`。`--detail` 列出每條規則由哪些題目覆蓋。 |
| `changelog.py add / show` | 只能往後加的改動紀錄，時間和編號由工具蓋。`add` 收一個 JSON 清單（一筆或多筆），任何一筆有錯就整批不寫。 |
| `state.py init / set / show` | 目前第幾輪、在哪個階段、狀態。 |

## 控制用量
所有 agent 共用同一份用量額度，而 agent 每做一步都會重送它目前為止讀過的全部內容，讀得越多、步數越多，耗量增加得越快。所以：
- **一次只跑一個 agent**，前一個的關卡過了才開下一個。下面每個步驟都是循序的，即使兩個 agent 互不相干也不並行。
- **每個 agent 只讀規格列出的檔案**。coder 分成計算與擷取兩個階段，各自只讀需要的部分。
- 被額度中斷時，從中斷的那個 agent 接續（同一個 agent 繼續），不要整個重跑。

## 第一輪

1. `state.py init <schedule>`，然後 `extract_sources.py <schedule>`。
2. **doc-agent** 產出草稿。關卡：`check.py <schedule> --stage doc` 通過（同時產生 `draft_v1.md` 與 `interface.json`）。
3. （`interface.json` 已由上一步產生。）
4. **coder-agent 階段 A**（計算）。關卡：`check.py <schedule> --stage code` 通過。
5. **coder-agent 階段 B**（擷取）。關卡：parser 能 import。
6. **test-agent**。關卡：`check.py <schedule> --stage tests` 通過。
7. **verify-agent**。它會自己跑 `check.py <schedule>`（lint、範例、獨立測試、覆蓋率），產出 `round_1.json` 與三份退件檔。關卡：`check.py <schedule> --stage report` 通過（報告欄位固定）。
8. 依報告的 `status` 決定下一步（見下）。

## 之後每一輪：一輪只修一層，上游優先

讀 `verify_reports/<schedule>/round_<n>.json`：

| `status` | 動作 |
|---|---|
| `passed` | 結束。把報告裡的 `dispute`、`convention_gap`、`notes`，以及 `coverage.json` 的 `untested_rules` 交給使用者過目。 |
| `needs_user` | 停下來，把 `unresolved` 的 finding 交給使用者。 |
| `needs_fix` | 依 `next_fix_layer` 修一層，然後輪數加一。 |

輪數加一前先確認沒超過上限（預設 3，`state.py` 會擋）。超過就把狀態設為 `round_limit_reached`，停下來交給使用者。

**`next_fix_layer` = `draft`**
1. doc-agent 以退件修正模式處理 `handoff_doc_agent.json`。關卡：`check.py --stage doc` 通過。
2. `interface.json` 已由上一步的 `check.py` 重新產生。輸入或輸出欄位有變動時，請 test-agent 更新受影響的題目。
3. coder-agent 階段 A 以退件修正模式，依改動紀錄重做受影響的部分。關卡：`check.py --stage code` 通過。`inputs` 有變動時，再跑一次階段 B。
4. 回到 verify-agent。

**`next_fix_layer` = `tests`**
1. test-agent 以退件修正模式處理 `handoff_test_agent.json`。關卡：`check.py --stage tests` 通過。
2. 回到 verify-agent。

**`next_fix_layer` = `code`**
1. coder-agent 以退件修正模式處理 `handoff_coder_agent.json`（通常只需階段 A）。關卡：`check.py --stage code` 通過。
2. 回到 verify-agent。

不是這一層的退件這一輪不處理。上游修完之後下游的問題可能消失或改變，所以每一輪都由 verify-agent 重新診斷，不沿用舊的退件。

每一輪結束建議做一次版本控制的提交，這樣每輪的實際差異都查得到，也能確認改動紀錄與實際改動相符。

## 沒有來源文件時的處理原則
- 有引用原文的測試題沒過：一定要裁決並修正，否則不通過。
- 只憑模型知識的測試題沒過，而且來源文件裡找不到可以裁決的原文：記為爭議，不擋流程。
- 一張表通過時的結論是「通過，另有 N 條未決爭議」。補了來源文件之後，爭議才有機會解開。

## 通過之後
1. 查 `_pending_dependencies.json`：有沒有別的表在等這張表的輸出。有的話把對方的 placeholder 換成真實呼叫，並對那張表重跑驗證。
2. 所有相關的表都通過後，才進入組裝。
