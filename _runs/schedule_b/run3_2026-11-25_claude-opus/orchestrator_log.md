# run3 orchestrator log（schedule_b，Claude Code 子 agent，model=opus）

- 2026-11-25 orchestrator：Claude Code 主 session（Opus 5.5）；四個 agent 以 Claude Code Agent 工具啟動（general-purpose，model opus），一次一個
- 起始條件與 run2 相同：prompts/、decisions/（D-001、D-002）、input_conventions.md、sources/、parser_tests/；_pending_*.json 為空；max_rounds 8
- 框架沿用 run2 期間的修正（lint provenance、report 關卡 hard_fail 規則）
- 權限：Claude Code 工具無法逐一攔截，改以 prompt 規定＋事後稽核 transcript；執行期間 _archive/ 暫時移到 ~/metaya_api/_pipeline_archive_hold
- 呼叫次數：事後從子 agent transcript 統計（每則 assistant 訊息 = 一次 API 呼叫）

## r1 doc
- 19 次 API 呼叫、21 次工具、約 8 分鐘；稽核 0 違規；關卡通過（0 error / 0 warning）
- 草稿：10 inputs、17 derived、10 result_fields（Line 1–8）、17 validations、2 examples、23 out_of_scope、15 missing_source
## r1 coder A
- 13 次 API 呼叫、15 次工具、約 4 分鐘；稽核 0 違規；關卡通過（範例 2/2）；歧義 7 筆
## r1 coder B
- 關卡通過（import ok）；見 sessions.jsonl
## r1 test
- 51 題；關卡通過；見 sessions.jsonl
## r1 verify
- 21 次 API 呼叫；稽核 0 違規；有讀 sources；報告關卡通過
- needs_fix → draft；blocking 1（F-002 draft_gap：form_type 大小寫與非 1099-INT/OID 時推導未定義）、dispute 1（tc_046）、convention_gap 1（F-003 → 使用者：C-5 純量清單元素空值）
- 測試 50/51、範例 2/2
- 決定：依 pipeline.md 進第 2 輪修 draft；convention_gap 不擋，最後交給使用者
## r2 fixdoc
- F-002 changed；revision 2；inputs/interface 無變動；關卡通過 → 下一步 coder A 修正（不需 B、不需 test）
## r2 fix coder A
- 程式不需改（已符合 r2）；歧義 A-001 移除、revision 對齊 2；關卡通過 → verify
## r2 verify
- passed；blocking 0、dispute 1（F-009 tc_046，預期值 pretrained_knowledge）、convention_gap 1（F-010，C-5 純量清單元素空值）
- orchestrator 確認通過成立：test_run 無 hard_fail/crashed/example_mismatch，唯一失敗為 dispute 且 basis=pretrained_knowledge
- state 設為 done/passed；_archive/ 搬回原位

## 真實案例 BIFENG（2026-11-25，parser gemini-3.1-flash-lite，3 次）
- L6 15,098 正確、7a/8 正確；L2 8,191 vs 9,962，少 K-1（Form 1065）box 5 利息 $1,771，3 次一致
- 原因：sources/schedule_b/ 沒有任何 K-1 文件；doc/test/verify 讀同一批來源，盲點一致，內部測試抓不到
- 使用者決定：補來源文件後再跑修正輪
  - 新增 sources：i1065sk1.pdf、i1120ssk.pdf、i1041sk1.pdf（2025 版，irs.gov/pub/irs-pdf/）
  - 1041 K-1：box 1 利息 → Schedule B Part I line 1；box 2a 股利 → Part II line 5
  - 1065 K-1 box 5 / 1120-S K-1 box 4 利息 → Form 1040 line 2b；1065 box 6a / 1120-S box 5a 股利 → line 3b
- _archive/ 再次暫移到 ~/metaya_api/_pipeline_archive_hold
## r3 doc（新來源）
- r3；inputs 10→11（新增 schedule_k1_entries）；result 欄位不變、line_1/line_5 公式改；+3 derived、+4 validations、+10 out_of_scope、EX-003；關卡通過
- 下一步：coder A → coder B（inputs 變動）→ test 更新（interface 變動）→ verify
## r3 coder A
- 範例 3/3；新增歧義 A-008；關卡通過 → coder B
## r3 coder B
- parser 加 K-1 規則；import ok → test 更新
## r3 test
- 新增 16 題（tc_052–067，K-1），共 67 題；關卡通過 → verify
## r3 verify
- needs_fix → tests；62/67，hard_fail tc_060/061/062/067（題目把 7a Q1、Q8 填成等於預設值卻預期不警告，違反 C-8 與 test_agent.md 自己的說明；tc_067 另漏 PTEP 警告）；dispute tc_046；convention_gap F-016
- verify 自己註明：這幾筆依通則而非原文判 test_bug，請使用者覆核。orchestrator 判斷：依據在 test_agent.md 規格內，屬系統規則，判 test_bug 合理，照流程進第 4 輪
- 同時（不影響 pipeline 檔案）用 BIFENG 驗證 K-1 擷取
- BIFENG（K-1 版，r3_4–r3_6，3 次）：L2 9,962、L6 15,098、7a/8 全部正確；Jason Kim LLC K-1 1,771 抓到
## r4 test fix
- F-011–F-013 changed（Part III 改明確作答）；F-014 Part III 改寫，但 PTEP 警告部分不改判（引 i1065sk1 Box 6a），has_warning 仍 false；關卡通過 → verify
## r4 verify
- needs_user：F-019（tc_067，PTEP 排除要不要發確認警告；原文沒寫）；65/67；dispute tc_046；convention_gap F-021
- 暫停等使用者；_archive/ 搬回
## 使用者裁決（2026-11-25）
- F-019：要發警告 → decisions D-003；tc_067 由 test-agent 改預期（test-agent 看不到 decisions，由 orchestrator 在任務中轉述裁決）
- F-021：採納 → input_conventions.md C-5 補條文（changelog actor=user）
- 第 5 輪：test 改 tc_067 → coder A 對齊新 C-5（結案 A-005）→ verify；_archive/ 再暫移
## r5 test
- tc_067 has_warning → true（依 F-019 裁決，標 pretrained_knowledge）；關卡通過 → coder A（C-5）
## r5 coder A
- 程式已符合新 C-5，不改；A-005 移除；關卡通過 → verify
## r5 verify
- needs_fix → draft：F-022（scope_statement 未列 D-003）；66/67（tc_046 dispute）；convention_gap 0
- 第 6 輪：doc 補範圍聲明 → coder A 對齊 revision → verify
## r6 doc
- scope_statement 補 D-003；r4；關卡通過 → coder A 對齊 revision
## r6 coder A
- 程式不改；ambiguities draft_revision → 4；關卡通過 → verify
## r6 verify
- passed；66/67（tc_046 dispute）、範例 3/3；orchestrator 確認通過成立；程式與 parser 自 BIFENG r3_4–6 後未改，真實案例結果仍有效
- state done/passed；_archive/ 搬回
