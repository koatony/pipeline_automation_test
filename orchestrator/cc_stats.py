"""Stats + access audit for one Claude Code subagent transcript (JSONL).

Usage: python3 cc_stats.py <transcript.jsonl> --label r1_doc --role doc --out <run-dir>
Appends one line to <run-dir>/sessions.jsonl and writes <run-dir>/audit_<label>.json.
One API call = one distinct assistant message.id.
"""
import argparse
import json
import re
from collections import Counter
from pathlib import Path

P = "pipeline_automation_test"
FORBIDDEN_ALL = [f"{P}/_archive", f"{P}/_runs", f"{P}/orchestrator", "_pipeline_archive_hold",
                 "TaxRAG/docs/how_to_fill_forms_docs/schedule_b", "processors/validators/schedule_b",
                 "processors/calculators/schedule_b", "processors/parsers/schedule_b",
                 "processors/processors/schedule_b", "processors/models/schedule_b"]
FORBIDDEN_ROLE = {
    "doc": [f"{P}/models/", f"{P}/validators/", f"{P}/calculators/", f"{P}/parsers/", f"{P}/processors/",
            f"{P}/tax_rules", f"{P}/test_cases/schedule_b/cases.json", "verify_reports/schedule_b/round_",
            "verify_reports/schedule_b/test_run", "verify_reports/schedule_b/handoff_test", "verify_reports/schedule_b/handoff_coder"],
    "coder": [f"{P}/sources/", f"{P}/test_cases/", "verify_reports/schedule_b/round_", "verify_reports/schedule_b/test_run",
              "verify_reports/schedule_b/handoff_doc", "verify_reports/schedule_b/handoff_test"],
    "test": [f"{P}/docs/", f"{P}/models/", f"{P}/validators/", f"{P}/calculators/", f"{P}/parsers/", f"{P}/processors/",
             f"{P}/tax_rules", f"{P}/feedback/", "verify_reports/schedule_b/round_", "verify_reports/schedule_b/test_run",
             "verify_reports/schedule_b/handoff_doc", "verify_reports/schedule_b/handoff_coder"],
    "verify": [],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("transcript")
    ap.add_argument("--label", required=True)
    ap.add_argument("--role", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    msgs, tools, touched = {}, Counter(), []
    first = last = None
    for line in open(a.transcript, encoding="utf-8"):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        ts = e.get("timestamp")
        if ts:
            first = first or ts
            last = ts
        m = e.get("message") or {}
        if e.get("type") != "assistant" or not isinstance(m, dict):
            continue
        mid = m.get("id") or e.get("uuid")
        if m.get("usage"):
            msgs[mid] = {"usage": m["usage"], "model": m.get("model")}
        for c in m.get("content") or []:
            if isinstance(c, dict) and c.get("type") == "tool_use":
                tools[c["name"]] += 1
                inp = c.get("input") or {}
                text = " ".join(str(inp.get(k, "")) for k in ("file_path", "path", "pattern", "command", "glob"))
                touched.append({"tool": c["name"], "text": text[:400]})

    usage = Counter()
    for v in msgs.values():
        for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"):
            usage[k] += v["usage"].get(k, 0) or 0
    models = Counter(v["model"] for v in msgs.values())

    violations = []
    for t in touched:
        for f in FORBIDDEN_ALL + FORBIDDEN_ROLE.get(a.role, []):
            if f in t["text"]:
                violations.append({**t, "rule": f})
        if t["tool"] in ("Grep", "Glob") and re.fullmatch(r"\s*(\S*/TaxRAG|\S*pipeline_automation_test)/?\s*.*", t["text"]) \
                and not re.search(r"pipeline_automation_test/\w", t["text"]):
            violations.append({**t, "rule": "recursive search over whole folder"})

    row = {"session": a.label, "role": a.role, "started": first, "ended": last, "api_calls": len(msgs),
           "models": dict(models), "tool_calls": sum(tools.values()), "tools": dict(tools), **usage,
           "total_tokens": sum(usage.values()), "violations": len(violations)}
    out = Path(a.out)
    with open(out / "sessions.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    json.dump({"row": row, "violations": violations, "touched": touched},
              open(out / f"audit_{a.label}.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(row, ensure_ascii=False))
    for v in violations[:20]:
        print("VIOLATION", v)


if __name__ == "__main__":
    main()
