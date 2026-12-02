"""Run every mechanical check for a schedule in one command and print a short summary. No LLM involved.

Usage (from anywhere):
  python3 check.py <schedule> --stage doc     lint the schema, regenerate draft_v1.md and interface.json
  python3 check.py <schedule> --stage code    doc checks + constants file check + the draft's own examples
  python3 check.py <schedule> --stage tests   lint the test cases only
  python3 check.py <schedule> --stage all     everything: code checks + independent tests + coverage  (default)
  python3 check.py <schedule> --stage report  check the latest verify report and the three handoff files
                                              against the fixed format in prompts/verify_agent.md

Prints one line per check, the error lines of any check that failed, and one line per test case that did
not pass. Full reports stay in verify_reports/<schedule>/ (test_run.json, example_run.json, coverage.json).
Exit code 0 when every check passed.
"""
import argparse
import glob
import json
import re
import os
import subprocess
import sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(TOOLS)
PY = sys.executable


def run(label, script, *args, keep=12):
    proc = subprocess.run([PY, os.path.join(TOOLS, script), *args], capture_output=True, text=True)
    lines = [l for l in (proc.stdout + proc.stderr).splitlines() if l.strip()]
    ok = proc.returncode == 0
    summary = next((l for l in reversed(lines) if l.lstrip().startswith("{")), lines[-1] if lines else "")
    print(f"[{'ok' if ok else 'FAIL'}] {label}: {summary}"[:400])
    if not ok:
        for l in lines[:-1][:keep]:
            print("      " + l[:300])
        if len(lines) - 1 > keep:
            print(f"      ... {len(lines) - 1 - keep} more line(s); run tools/{script} to see all")
    return ok

# 驗證code agent的自帶範例 並且有人改完要跑test agent內的所有題目
def failed_cases(schedule, report, limit=25):
    path = os.path.join(ROOT, "verify_reports", schedule, report)
    if not os.path.exists(path):
        return True
    data = json.load(open(path, encoding="utf-8"))
    
    # 挑出所有out come 不為 passed 的 case
    bad = [c for c in data.get("cases", []) if c.get("outcome") != "passed"]
    
    # 印出: 哪個欄位預期多少 實際多少
    for c in bad[:limit]:
        diffs = "; ".join(f"{f['id']} expected {f['expected']!r} got {f['actual']!r} ({f.get('basis')})"
                          for f in c.get("fields", []) if not f.get("match"))
        codes = sorted({i.get("code") for i in c.get("validation_issues") or []})
        print(f"      {c['id']} {c['outcome']}: {diffs or c.get('error')}"[:500] + (f" | issued {codes}" if codes else ""))
    if len(bad) > limit:
        print(f"      ... {len(bad) - limit} more; see verify_reports/{schedule}/{report}")
    invalid = data.get("invalid_cases") or []
    invalid = list(invalid.items()) if isinstance(invalid, dict) else list(invalid)
    for c in invalid[:limit]:
        print(f"      INVALID {json.dumps(c, ensure_ascii=False)[:300]}")
    return not bad and not invalid

# 報告的最頂層必填欄位 定義 round_N.json 最外層只允許且必須包含這 9 個 key，多了或漏了都算驗證失敗。
REPORT_KEYS = ["schedule", "round", "draft_version", "draft_revision", "status", "next_fix_layer",
               "counts", "findings", "notes"]

# 每一個 issue 物件必須包含的基礎資訊
FINDING_KEYS = ["id", "source", "rule_ids", "verdict", "blocking", "assigned_to", "evidence"]

# 三方對照機制：Test vs Draft vs Code
TDC_KEYS = ["T", "D", "C", "d_derivation"]

# 限制 Verify-Agent 只能在這些標準分類裡做判定，不能自己造詞
VERDICTS = ("code_bug", "draft_bug", "draft_gap", "test_bug", "unresolved", "dispute", "convention_gap", "no_action")

# 問題修訂責任人，限制只能指派給這五個對象之一
ASSIGNEES = ("doc-agent", "coder-agent", "test-agent", "user", "none")

# 確保 Verify-Agent 指派的修復層級沒有邏輯矛盾
LAYER_OF = {"doc-agent": "draft", "test-agent": "tests", "coder-agent": "code"}


# 抓出最新一輪的報告：在 verify_reports/<schedule>/ 底下找到最新的一份 round_N.json。
# 格式對不對
# 版本有沒有對上
# 數字有沒有算錯
# 派工邏輯合不合理
# 只要有一項不合規格，就印出錯誤並回傳 False（退件）。
# 全部符合規矩才放行進入下一輪迭代。
def check_report(schedule):
    """Validate the latest round_N.json and the handoff files against the fixed format."""
    base = os.path.join(ROOT, "verify_reports", schedule)
    paths = glob.glob(os.path.join(base, "round_*.json"))
    if not paths:
        print("[FAIL] verify report: no round_N.json")
        return False
    path = max(paths, key=lambda q: int(re.search(r"round_(\d+)\.json$", q).group(1)))
    name, errors = os.path.basename(path), []
    try:
        r = json.load(open(path, encoding="utf-8"))
    except ValueError as exc:
        print(f"[FAIL] verify report: {name} is not valid JSON: {exc}")
        return False

    extra, missing = sorted(set(r) - set(REPORT_KEYS)), [k for k in REPORT_KEYS if k not in r]
    if extra:
        errors.append(f"keys not allowed at top level: {extra}")
    if missing:
        errors.append(f"missing top-level keys: {missing}")
    if r.get("round") != int(re.search(r"round_(\d+)\.json$", name).group(1)):
        errors.append("'round' does not match the file name")
    schema = json.load(open(os.path.join(ROOT, "docs", "how_to_fill_forms_docs", schedule, "schema_v1.json"),
                            encoding="utf-8"))
    if (r.get("draft_version"), r.get("draft_revision")) != (schema["version"], schema["revision"]):
        errors.append(f"draft_version / draft_revision should be {schema['version']} / {schema['revision']}")

    findings = r.get("findings") if isinstance(r.get("findings"), list) else []
    for f in findings:
        fid = f.get("id", "?")
        allowed = set(FINDING_KEYS)
        from_case = str(f.get("source", "")).startswith(("test:", "example:"))
        if from_case:
            allowed |= set(TDC_KEYS)
        if f.get("verdict") == "convention_gap":
            allowed.add("suggested_convention")
            if not str(f.get("suggested_convention") or "").strip():
                errors.append(f"{fid}: convention_gap needs 'suggested_convention'")
        bad = sorted(set(f) - allowed)
        if bad:
            errors.append(f"{fid}: keys not allowed here: {bad}")
        need = [k for k in FINDING_KEYS + (TDC_KEYS if from_case else []) if k not in f]
        if need:
            errors.append(f"{fid}: missing keys: {need}")
        if not re.fullmatch(r"F-\d{3,}", str(fid)):
            errors.append(f"{fid}: id must look like F-001")
        if f.get("verdict") not in VERDICTS:
            errors.append(f"{fid}: unknown verdict {f.get('verdict')!r}")
        if f.get("assigned_to") not in ASSIGNEES:
            errors.append(f"{fid}: unknown assigned_to {f.get('assigned_to')!r}")
        if not isinstance(f.get("blocking"), bool):
            errors.append(f"{fid}: blocking must be true or false")
        if f.get("verdict") in ("dispute", "convention_gap", "no_action") and f.get("blocking") is True:
            errors.append(f"{fid}: {f.get('verdict')} cannot be blocking")
    ids = [f.get("id") for f in findings]
    if len(ids) != len(set(ids)):
        errors.append("duplicate finding ids")

    want_counts = {"blocking": sum(1 for f in findings if f.get("blocking") is True),
                   "dispute": sum(1 for f in findings if f.get("verdict") == "dispute"),
                   "convention_gap": sum(1 for f in findings if f.get("verdict") == "convention_gap")}
    if r.get("counts") != want_counts:
        errors.append(f"counts should be {want_counts}")
    blocking = [f for f in findings if f.get("blocking") is True]
    agents = [f.get("assigned_to") for f in blocking if f.get("assigned_to") in LAYER_OF]
    if not blocking:
        want = ("passed", None)
    elif agents:
        want = ("needs_fix", next(LAYER_OF[a] for a in ("doc-agent", "test-agent", "coder-agent") if a in agents))
    else:
        want = ("needs_user", None)
    # Cases that failed in the latest test/example run must each be resolved by a blocking finding
    # (pipeline.md: a cited expectation that fails must be ruled on and fixed; only pretrained-knowledge
    # mismatches, reported by run_tests as "dispute", may stay non-blocking).
    blocking_sources = " ".join(str(f.get("source", "")) for f in blocking)
    for kind, fname in (("test", "test_run.json"), ("example", "example_run.json")):
        rp = os.path.join(base, fname)
        if not os.path.exists(rp):
            continue
        for case in json.load(open(rp, encoding="utf-8")).get("cases", []):
            if case.get("outcome") in ("hard_fail", "crashed", "example_mismatch") and \
                    not re.search(rf"{kind}:[^ ]*\b{re.escape(str(case.get('id')))}\b", blocking_sources):
                errors.append(f"{kind} {case.get('id')} is {case.get('outcome')} in {fname} but no blocking finding "
                              f"has source '{kind}:{case.get('id')}'. A failed cited expectation must be ruled on with "
                              f"blocking: true (assigned to the layer at fault, or to user as unresolved); "
                              f"re-check the verdict table and the source text, do not downgrade it")
    if (r.get("status"), r.get("next_fix_layer")) != want:
        errors.append(f"status / next_fix_layer ({r.get('status')} / {r.get('next_fix_layer')}) do not match the findings "
                      f"({len(blocking)} blocking). First check that every finding's 'blocking' follows the verdict table "
                      f"in verify_agent.md; do not change status just to make this check pass. If the findings are right, "
                      f"status / next_fix_layer is {want[0]} / {want[1]}")
    notes = r.get("notes")
    if not isinstance(notes, list) or len(notes) > 5 or any(not isinstance(n, str) for n in notes):
        errors.append("notes must be a list of at most 5 strings")

    for role, agent in (("doc", "doc-agent"), ("test", "test-agent"), ("coder", "coder-agent")):
        hp = os.path.join(base, f"handoff_{role}_agent.json")
        if not os.path.exists(hp):
            errors.append(f"handoff_{role}_agent.json is missing")
            continue
        h = json.load(open(hp, encoding="utf-8"))
        if sorted(h) != ["findings", "round", "schedule"] or h.get("round") != r.get("round"):
            errors.append(f"handoff_{role}_agent.json: keys must be schedule, round, findings; round must match")
            continue
        want_ids = sorted(f["id"] for f in blocking if f.get("assigned_to") == agent)
        got_ids = sorted(x.get("finding") for x in h.get("findings", []))
        if want_ids != got_ids:
            errors.append(f"handoff_{role}_agent.json lists {got_ids}, expected {want_ids}")
        for x in h.get("findings", []):
            if sorted(x) != ["evidence", "finding", "issue", "rule_ids"]:
                errors.append(f"handoff_{role}_agent.json {x.get('finding')}: keys must be finding, rule_ids, issue, evidence")

    print(f"[{'ok' if not errors else 'FAIL'}] verify report {name}: {len(findings)} finding(s), "
          f"{want_counts['blocking']} blocking, status {r.get('status')}")
    for e in errors:
        print("      " + e)
    return not errors


# python3 check.py schedule_b（預設跑 all）
# python3 check.py schedule_b --stage doc
# python3 check.py schedule_b --stage report

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("schedule")
    ap.add_argument("--stage", choices=("doc", "code", "tests", "all", "report"), default="all")
    args = ap.parse_args()
    s, ok = args.schedule, True

    if args.stage == "report":
        ok = check_report(s)
        print("ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED")
        sys.exit(0 if ok else 1)

    if args.stage == "tests":
        ok &= run("test cases format", "run_tests.py", s, "--lint-only")
        sys.exit(0 if ok else 1)
    
    
    # --stage doc	✅ 會	專門用來產出這三個檔案給文件階段用。
    # --stage code	✅ 會	寫程式前必須確認 schema 與 interface 是最新的。
    # --stage all（預設）	✅ 會	全套檢查，這三個是基底，一定會跑。


    # lint_schema.py：先確保規格 JSON 沒有打錯字、型態沒有填反。
    # render_draft.py：從 JSON 自動轉出給人類看的 draft_v1.md。
    # export_interface.py：從 JSON 自動匯出不含規則的輸入輸出介面 interface.json。

    
    
    ok &= run("schema lint", "lint_schema.py", s)
    ok &= run("draft_v1.md (generated)", "render_draft.py", s)
    ok &= run("interface.json (generated)", "export_interface.py", s)
    



    
    # 【階段一：Code 階段基本自檢】（--stage code 或 --stage all 會執行）
    # 目的：Coder-Agent 寫完程式後，至少要通過「常數格式檢驗」與「草稿自帶的範例題」
    if args.stage in ("code", "all"):

        # 1. 檢查稅務常數資料檔（如 2025 年門檻 $1500 等 JSON）格式與型態是否正確
        ok &= run("constants file", "lint_schema.py", s, "--constants")
        
        # 2. 執行草稿自帶的示範範例（通常為 2 題），結果寫入 example_run.json
        run("draft examples", "run_tests.py", s, "--examples")
        
        # 3. 檢查範例是否有算錯或報錯，有任何一題未通過則 ok 設為 False
        ok &= failed_cases(s, "example_run.json")

    # 【階段二：All 階段終極總驗收】（只有 --stage all 會執行，Verify-Agent 審查專用）
    # 目的：進行雙盲獨立測試（54 題），使用 Coder 沒看過的題庫盲測，並計算規則覆蓋率
    if args.stage == "all":
        # 1. 執行 Test-Agent 獨立撰寫的 54 題獨立測試題庫，結果寫入 test_run.json
        run("independent tests", "run_tests.py", s)
        # 2. 逐題核對 54 題的預期答案與實際計算結果，若有差異印出 diff
        ok &= failed_cases(s, "test_run.json")
        # 3. 計算測試覆蓋率，確認稅法規則與條件分支皆有涵蓋
        ok &= run("coverage", "coverage.py", s)
    
    print("ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
