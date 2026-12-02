#!/bin/bash
# Run a sequence of pipeline steps, each followed by its gate; stop at the first failed gate.
# Usage (from TaxRAG root): bash pipeline_automation_test/orchestrator/chain.sh <run-dir> <round> <step> [<step> ...]
# steps: coderA coderB test verify fixdoc fixcoderA fixcoderB fixtest
set -u
export PATH="$HOME/miniconda3/envs/Metaya/bin:$PATH"   # project env (langchain_core etc.)
RUN=$1; ROUND=$2; shift 2
S=schedule_b
T=pipeline_automation_test/tools
AG="python3 pipeline_automation_test/orchestrator/run_agent.py --run-dir $RUN --schedule $S --round $ROUND --max-calls 200"
LOG=$RUN/orchestrator_log.md

gate() {  # name, command
  local out; out=$(eval "$2" 2>&1); local rc=$?
  echo "$out" | tail -15 > "$RUN/gate_r${ROUND}_$1.txt"
  if [ $rc -eq 0 ]; then echo "- r$ROUND $1 關卡：通過" >> "$LOG"; return 0; fi
  echo "- r$ROUND $1 關卡：失敗（見 gate_r${ROUND}_$1.txt），chain 停止" >> "$LOG"
  echo "GATE FAILED: $1"; echo "$out" | tail -15; return 1
}

for step in "$@"; do
  case $step in
    coderA|fixcoderA)
      python3 $T/state.py set $S --stage $([ $step = coderA ] && echo coder || echo fix_code) --status in_progress --round $ROUND --note "coder phase A (gemini)" >/dev/null
      task="你是 coder-agent，這次只做「階段 A：計算」。依規格讀 schema_v1.json、常數表、input_conventions.md 與風格參考，產出 models/validators/calculators/processors 的 schedule_b.py、tax_rules/、feedback/schedule_b/ambiguities.json，最後執行 python3 pipeline_automation_test/tools/check.py schedule_b --stage code 並修到通過。"
      [ $step = fixcoderA ] && task="你是 coder-agent，第 $ROUND 輪退件修正模式，這次只做「階段 A：計算」。先執行 python3 pipeline_automation_test/tools/brief.py schedule_b --for coder，依退件與草稿改動修正程式，更新歧義紀錄，用 changelog.py 記錄改動，最後 check.py schedule_b --stage code 修到通過。"
      $AG --role coder --stage $step --task "$task" > "$RUN/stdout_r${ROUND}_$step.txt" 2>&1
      gate $step "python3 $T/check.py $S --stage code" || exit 1 ;;
    coderB|fixcoderB)
      task="你是 coder-agent，這次只做「階段 B：擷取」。依規格只讀 schema 的 inputs 區塊與 processors/base_parser.py、processors/parsers/schedule_e.py，產出 pipeline_automation_test/parsers/schedule_b.py（類別 ScheduleBLLMParser），完成後確認可以 import。"
      $AG --role coder --stage $step --task "$task" > "$RUN/stdout_r${ROUND}_$step.txt" 2>&1
      gate $step "python3 -c 'from pipeline_automation_test.parsers.schedule_b import ScheduleBLLMParser'" || exit 1 ;;
    test|fixtest)
      python3 $T/state.py set $S --stage $([ $step = test ] && echo test || echo fix_tests) --status in_progress --round $ROUND --note "test-agent (gemini)" >/dev/null
      task="你是 test-agent。只依 sources/schedule_b/text/ 的來源文件與 test_cases/schedule_b/interface.json，獨立出題寫到 test_cases/schedule_b/cases.json，最後執行 python3 pipeline_automation_test/tools/check.py schedule_b --stage tests 並修到通過。"
      [ $step = fixtest ] && task="你是 test-agent，第 $ROUND 輪退件修正模式。先執行 python3 pipeline_automation_test/tools/brief.py schedule_b --for test，依 handoff_test_agent.json 與來源文件修正題目、寫回覆檔、用 changelog.py 記錄，最後 check.py schedule_b --stage tests 修到通過。"
      $AG --role test --stage $step --task "$task" > "$RUN/stdout_r${ROUND}_$step.txt" 2>&1
      gate $step "python3 $T/check.py $S --stage tests" || exit 1 ;;
    fixdoc)
      python3 $T/state.py set $S --stage fix_draft --status in_progress --round $ROUND --note "doc-agent fix (gemini)" >/dev/null
      task="你是 doc-agent，第 $ROUND 輪退件修正模式。先執行 python3 pipeline_automation_test/tools/brief.py schedule_b --for doc，依 verify_reports/schedule_b/handoff_doc_agent.json 逐條處理、寫 feedback/schedule_b/doc_agent_response.json、revision 加 1、用 changelog.py 記錄，最後 check.py schedule_b --stage doc 修到通過。"
      $AG --role doc --stage $step --task "$task" > "$RUN/stdout_r${ROUND}_$step.txt" 2>&1
      gate $step "python3 $T/check.py $S --stage doc" || exit 1 ;;
    verify)
      python3 $T/state.py set $S --stage verify --status in_progress --round $ROUND --note "verify-agent (gemini)" >/dev/null
      task="你是 verify-agent，這是 schedule_b 第 $ROUND 輪。依規格先 brief.py --for verify、跑 check.py schedule_b，診斷後寫 verify_reports/schedule_b/round_$ROUND.json 與三份 handoff 檔，最後 check.py schedule_b --stage report 修到通過。"
      $AG --role verify --stage $step --task "$task" > "$RUN/stdout_r${ROUND}_$step.txt" 2>&1
      gate verify "python3 $T/check.py $S --stage report" || exit 1 ;;
    *) echo "unknown step $step"; exit 2 ;;
  esac
done
echo "CHAIN DONE"
