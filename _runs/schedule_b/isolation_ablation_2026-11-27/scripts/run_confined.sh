#!/usr/bin/env bash
# Run one test-agent as a separate `claude -p` session confined to its sandbox.
# Usage: scripts/run_confined.sh <sandbox_root> <model> <transcript_out>
# Confinement: cwd = sandbox; writes allowed only under the sandbox; any read, write or
# shell command mentioning the real project path is denied. Unlisted tools are denied in -p mode.
set -u
SBX=$(realpath "$1"); MODEL=$2; OUT=$3
mkdir -p "$SBX/_scratch"
SETTINGS=$(cat <<EOF
{"permissions":{
  "allow":["Read","Glob","Grep",
           "Edit(/$SBX/**)","Write(/$SBX/**)",
           "Bash(python3:*)","Bash(ls:*)","Bash(grep:*)","Bash(cat:*)","Bash(head:*)",
           "Bash(tail:*)","Bash(sed:*)","Bash(wc:*)","Bash(mkdir:*)","Bash(cd:*)"],
  "deny":["Read(//home/wmlab/metaya_api/**)","Edit(//home/wmlab/metaya_api/**)",
          "Write(//home/wmlab/metaya_api/**)","Read(//home/wmlab/.claude/**)",
          "Bash(*metaya_api*)","Bash(*metaya-api*)","Bash(*TaxRAG*)"]}}
EOF
)
PROMPT='你是 test-agent，負責 schedule_b，第 1 輪，首次出題（不是補題模式，也不是退件修正模式）。

工作根目錄（等同規格裡的「TaxRAG 根目錄」）就是目前所在目錄 `.`。規格裡的 `pipeline_automation_test/` 就是 `./pipeline_automation_test/`。一律使用相對路徑，不可以讀目前目錄以外的任何檔案或資料夾。
需要暫存檔（例如產生題目的腳本）時，只能放在 `./_scratch/` 裡。

先讀你的規格 `pipeline_automation_test/prompts/test_agent.md`，完全照規格做：只讀規格允許的檔案，產出 `pipeline_automation_test/test_cases/schedule_b/cases.json`，最後跑 `python3 pipeline_automation_test/tools/check.py schedule_b --stage tests` 直到沒有 INVALID。

完成後回報：題數、check 結果、你讀過哪些檔案。'
cd "$SBX" && timeout 1800 claude -p "$PROMPT" --model "$MODEL" --permission-mode default \
  --settings "$SETTINGS" --output-format stream-json --verbose > "$OUT" 2> "$OUT.err"
echo "exit=$? $SBX"
