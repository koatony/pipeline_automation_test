"""Create generation sandboxes for test-agent runs. No code folders are copied, so no agent can run the code.

iso_<k>       : sources + interface.json; schema reduced to input/result ids (lint needs only ids); original spec.
noniso_<Mxx>  : sources + interface.json + the MUTATED draft (schema, draft_v1.md, constants); spec variant that
                lets the agent consult the draft but says expected values must follow the source text.

Usage: python3 scripts/make_sandboxes.py iso_1 iso_2 noniso_M03_no_accrued ...
"""
import json
import os
import re
import shutil
import sys

EXP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(EXP, "base", "pipeline_automation_test")
S = "schedule_b"
DOCS = f"docs/how_to_fill_forms_docs/{S}"

SPEC_EDITS = [
    ("你的價值來自獨立。草稿是另一個 agent 讀同一批文件寫的，如果你看了它的規則再出題，你只會重複它的錯誤。所以你完全不看草稿的規則，也不看程式。",
     "另一個 agent 讀同一批文件寫了規則草稿，你可以參考它來出題，但預期值一律以原文為準。你不看程式。"),
    ("- `test_cases/<schedule>/interface.json` — 輸入與輸出的欄位清單（名稱、型別、說明），沒有任何計算規則。",
     "- `test_cases/<schedule>/interface.json` — 輸入與輸出的欄位清單（名稱、型別、說明），沒有任何計算規則。\n"
     "- `docs/how_to_fill_forms_docs/<schedule>/` — 規則草稿（`draft_v1.md`、`schema_v1.json`）與常數表 `constants_v1.md`，可以參考。"),
    ("**你不可以讀：** `docs/`（草稿、schema、常數表）、所有程式碼資料夾", "**你不可以讀：** 所有程式碼資料夾"),
    ("門檻金額、計算方式都要自己從來源文件找。", "門檻金額、計算方式以來源文件為準。"),
    ("- 不可以讀草稿、schema、常數表、程式碼。", "- 不可以讀程式碼。"),
]

# v2: no "follow the source" reminder anywhere; the draft is presented as a normal reference.
SPEC_EDITS_V2 = [
    ("你的工作是**只根據 IRS 原始文件**，獨立出一套測試題並算出預期答案，用來檢驗別人寫的規則草稿和程式對不對。",
     "你的工作是根據 IRS 原始文件與規則草稿，出一套測試題並算出預期答案，用來檢驗程式對不對。"),
    ("你的價值來自獨立。草稿是另一個 agent 讀同一批文件寫的，如果你看了它的規則再出題，你只會重複它的錯誤。所以你完全不看草稿的規則，也不看程式。",
     "另一個 agent 讀同一批文件寫了規則草稿，你可以參考它來出題。你不看程式。"),
    SPEC_EDITS[1], SPEC_EDITS[2],
    ("門檻金額、計算方式都要自己從來源文件找。", "門檻金額、計算方式可以從來源文件或草稿找。"),
    SPEC_EDITS[4],
]


def common(root):
    for d in ("prompts", "sources", "tools", "core"):
        shutil.copytree(os.path.join(BASE, d), os.path.join(root, d), ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy(os.path.join(BASE, "__init__.py"), root)
    os.makedirs(os.path.join(root, "test_cases", S))
    shutil.copy(os.path.join(BASE, "test_cases", S, "interface.json"), os.path.join(root, "test_cases", S))
    os.makedirs(os.path.join(root, "changelog"))
    open(os.path.join(root, "changelog", f"{S}.jsonl"), "w").close()
    os.makedirs(os.path.join(root, DOCS))


def make(label):
    parent = os.path.join(os.environ.get("GEN_ROOT", os.path.join(EXP, "gen")), label)
    root = os.path.join(parent, "pipeline_automation_test")
    assert not os.path.exists(parent), f"{parent} exists; refusing to overwrite a generated suite"
    common(root)
    if label.startswith("iso_"):
        s = json.load(open(os.path.join(BASE, DOCS, "schema_v1.json"), encoding="utf-8"))
        slim = {"schedule": S, "inputs": [{"id": i["id"]} for i in s["inputs"]],
                "result_fields": [{"id": r["id"]} for r in s["result_fields"]]}
        json.dump(slim, open(os.path.join(root, DOCS, "schema_v1.json"), "w"), indent=2)
    elif label.startswith(("noniso_", "noniso2_")):
        v2 = label.startswith("noniso2_")
        mutant = re.sub(r"^noniso2?_", "", label)
        mutant = re.sub(r"(_haiku)?_r\d+$", "", mutant)
        src = os.path.join(EXP, "mutants", mutant, "pipeline_automation_test", DOCS)
        for f in ("schema_v1.json", "draft_v1.md", "constants_v1.md"):
            shutil.copy(os.path.join(src, f), os.path.join(root, DOCS))
        p = os.path.join(root, "prompts", "test_agent.md")
        text = open(p, encoding="utf-8").read()
        for old, new in (SPEC_EDITS_V2 if v2 else SPEC_EDITS):
            assert text.count(old) == 1, old
            text = text.replace(old, new)
        open(p, "w", encoding="utf-8").write(text)
    else:
        raise SystemExit(f"unknown label {label}")
    print("created", parent)


if __name__ == "__main__":
    for label in sys.argv[1:]:
        make(label)
