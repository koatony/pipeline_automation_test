"""變更紀錄 CLI 工具（Changelog CLI）。

所有 Agent（如 doc-agent, coder-agent）被嚴格禁止直接編輯 changelog 檔案，
必須透過本工具來記錄變更，以確保自動蓋上時間戳、流水號，並通過格式防呆校驗。

使用範例：
  1. 新增變更紀錄（add）：
     python3 changelog.py add <schedule> --actor doc-agent --round 2 <<'EOF'
     [
       {"files": ["..."], "ids": ["..."], "change": "...", "reason": "...", "finding": "F-003", "citation": "..."}
     ]
     EOF

  2. 查詢變更歷史（show）：
     python3 changelog.py show <schedule> [--id line_4] [--actor doc-agent]
"""
import argparse
import json
import os
import sys

# 確保支援從 tools/ 目錄直接執行，或從專案根目錄執行
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.changelog_repo import ACTORS, append_entries, read_changelog

# 向後相容別名：支援外部以 `from changelog import read` 方式呼叫
read = read_changelog


def add(args):
    """處理 `changelog.py add` 指令：從標準輸入（stdin）讀取 JSON 並追加紀錄。"""
    try:
        # 從管道或重導向輸入讀取變更清單
        items = json.loads(sys.stdin.read())
    except json.JSONDecodeError as exc:
        sys.exit(f"not valid JSON, nothing written: {exc}")

    try:
        # 呼叫核心函式寫入並取得本次分配的流水號區間
        first_seq, last_seq = append_entries(args.schedule, args.actor, args.round, items)
    except ValueError as exc:
        sys.exit(str(exc))

    # 印出成功寫入的序號範圍（例如 logged #44..#46）
    print(f"logged #{first_seq}" + (f"..#{last_seq}" if last_seq > first_seq else ""))


def show(args):
    """處理 `changelog.py show` 指令：讀取並依條件（--id, --actor）過濾印出歷史變更。"""
    for entry in read_changelog(args.schedule):
        # 若指定了 --id，過濾掉與該 id 無關的紀錄
        if args.id and args.id not in entry["ids"]:
            continue
        # 若指定了 --actor，過濾掉非該角色提交的紀錄
        if args.actor and args.actor != entry["actor"]:
            continue
        # 符合條件則逐行以 JSON 格式輸出
        print(json.dumps(entry, ensure_ascii=False))


def main():
    """CLI 命令列解析進入點，設定 `add` 與 `show` 兩個子命令。"""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    
    # 註冊 add 子指令
    p = sub.add_parser("add")
    p.add_argument("schedule")
    p.add_argument("--actor", required=True, choices=ACTORS)
    p.add_argument("--round", required=True, type=int)
    
    # 註冊 show 子指令
    p = sub.add_parser("show")
    p.add_argument("schedule")
    p.add_argument("--id")
    p.add_argument("--actor")
    
    args = parser.parse_args()
    # 根據輸入的子命令派發給 add 或 show 函式
    {"add": add, "show": show}[args.command](args)


if __name__ == "__main__":
    main()
