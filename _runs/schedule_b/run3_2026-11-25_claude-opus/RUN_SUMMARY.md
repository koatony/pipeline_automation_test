# Schedule B 第三次執行（run3）成績單：Claude Code 子 agent（Opus）

- 2026-11-25 17:01–17:24（約 23 分鐘）；orchestrator：Claude Code 主 session；agent：Agent 工具 general-purpose，model opus（claude-opus-5-5）
- 起始條件同 run2；框架含 run2 期間的修正（lint provenance、report 關卡 hard_fail 規則）
- 權限：prompt 規定＋事後稽核 transcript（audit_*.json），違規 0；執行期間 _archive/ 暫移出

## 結果：第 2 輪通過
- 獨立測試 50/51（唯一沒過 tc_046 為 dispute，預期值是 pretrained_knowledge）；草稿範例 2/2
- 未決：dispute 1（F-009）、convention_gap 1（F-010：C-5 純量清單元素空值處理，需使用者決定）
- 覆蓋率：result_fields 8/10、derived_objects 13/17、validations 10/17；未測規則 13 條（見 coverage.json）
- 草稿 v1 r2：10 inputs、17 derived、10 result_fields、17 validations、2 examples、23 out_of_scope、15 missing_source

## 用量
| agent | sessions | API 呼叫 | 工具呼叫 | 輸出 tokens | 快取寫入 | 快取讀取 |
|---|---|---|---|---|---|---|
| doc | 2 | 26 | 29 | 64,211 | 185,199 | 1,878,406 |
| coder | 3 | 26 | 28 | 38,222 | 177,429 | 1,665,553 |
| test | 1 | 9 | 9 | 25,039 | 74,313 | 463,270 |
| verify | 2 | 32 | 32 | 18,490 | 126,887 | 1,912,742 |
| 合計 | 8 | 93 | 98 | 145,962 | 563,828 | 5,919,971 |

改動紀錄 3 筆（doc 2、coder 1）。

## 每輪
| 輪 | 步驟 | 結果 |
|---|---|---|
| 1 | doc → coder A → coder B → test → verify | needs_fix → draft（F-002：form_type 比對方式未定義） |
| 2 | doc 修正 → coder A（程式不需改）→ verify | passed |

## 檔案
- orchestrator_log.md、sessions.jsonl（每個 agent 一行）、audit_*.json（每次工具呼叫與稽核）、transcript_*.jsonl（完整對話）

---
# 更新（同日）：補 K-1 來源後的修正輪（第 3–6 輪）

## 起因
真實案例 BIFENG（parser gemini-3.1-flash-lite）L2 少 $1,771：K-1（Form 1065）box 5 利息。sources/ 沒有任何 K-1 文件，四個 agent 讀同一批來源，盲點一致。
使用者核准新增 sources：i1065sk1.pdf、i1120ssk.pdf、i1041sk1.pdf（2025）。

## 每輪
| 輪 | 步驟 | 結果 |
|---|---|---|
| 3 | doc（新來源）→ coder A → coder B → test（+16 題）→ verify | needs_fix → tests（4 題把 Part III 填成預設值卻預期不警告） |
| 4 | test 修 → verify | needs_user：F-019 PTEP 排除要不要發確認警告 |
| — | 使用者裁決：要發（D-003）；F-021 採納（C-5 補字串清單元素） | |
| 5 | test 改 tc_067 → coder A（程式已符合 C-5）→ verify | needs_fix → draft（範圍聲明漏列 D-003） |
| 6 | doc 補聲明 → coder A 對齊 revision → verify | **passed** |

## 最終結果（第 6 輪）
- 獨立測試 66/67（tc_046 dispute，預期值 pretrained_knowledge）；範例 3/3
- 覆蓋率：result_fields 8/10、derived_objects 16/20、validations 14/21；未測規則 13
- 草稿 v1 r4：11 inputs（含 schedule_k1_entries）
- BIFENG（3 次）：L2 9,962、L6 15,098、7a/8 全部與 CPA 正解一致
- 改動紀錄 26 筆（user 2）

## 全部用量（第 1–6 輪）
| agent | sessions | API 呼叫 | 輸出 tokens | 快取寫入 | 快取讀取 |
|---|---|---|---|---|---|
| doc | 4 | 51 | 95,662 | 341,727 | 3,682,173 |
| coder | 7 | 57 | 56,473 | 337,223 | 3,171,405 |
| test | 4 | 35 | 48,481 | 227,072 | 1,745,800 |
| verify | 6 | 80 | 55,847 | 344,841 | 4,737,525 |
| 合計 | 21 | 223 | 256,463 | 1,250,863 | 13,336,903 |
稽核違規 0。
