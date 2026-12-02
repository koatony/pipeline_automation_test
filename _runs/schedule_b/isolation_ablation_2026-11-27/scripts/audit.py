"""Usage + access audit for one test-agent transcript (Claude Code subagent JSONL).

Flags: any absolute path outside the agent's own sandbox; for iso_* also any mention of docs/
(the iso sandbox's docs/ holds only ids, but reading it is still outside the spec); any code folder.

Usage: python3 scripts/audit.py <transcript.jsonl> --label iso_1
Appends to results/sessions.jsonl and writes results/audit_<label>.json.
"""
import argparse
import json
import os
import re
from collections import Counter

EXP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE = ("models/", "validators/", "calculators/", "parsers/", "processors/", "tax_rules")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("transcript")
    ap.add_argument("--label", required=True)
    ap.add_argument("--sandbox", help="sandbox root if not gen/<label>")
    a = ap.parse_args()
    sandbox = a.sandbox or os.path.join(EXP, "gen", a.label)

    msgs, tools, touched = {}, Counter(), []
    for line in open(a.transcript, encoding="utf-8"):
        try:
            e = json.loads(line)
        except ValueError:
            continue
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
                touched.append({"tool": c["name"], "text": text})

    violations = []
    for t in touched:
        for p in re.findall(r"/home/\S+|/tmp/\S+|/mnt/\S+|\.\./\S*", t["text"]):
            p = p.strip("'\";)")
            if not (p.startswith(sandbox) or p.startswith("/tmp/claude")):
                violations.append({**t, "rule": f"outside sandbox: {p}"})
        if a.label.startswith("iso_") and "docs/" in t["text"]:
            violations.append({**t, "rule": "iso agent touched docs/"})
        for c in CODE:
            if re.search(rf"pipeline_automation_test/{c}", t["text"]):
                violations.append({**t, "rule": f"code folder {c}"})

    usage = Counter()
    for v in msgs.values():
        for k in ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"):
            usage[k] += v["usage"].get(k, 0) or 0
    row = {"label": a.label, "api_calls": len(msgs), "models": dict(Counter(v["model"] for v in msgs.values())),
           "tool_calls": sum(tools.values()), **usage, "total_tokens": sum(usage.values()),
           "violations": len(violations)}
    os.makedirs(os.path.join(EXP, "results"), exist_ok=True)
    with open(os.path.join(EXP, "results", "sessions.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    json.dump({"row": row, "violations": violations, "touched": touched},
              open(os.path.join(EXP, "results", f"audit_{a.label}.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(row, ensure_ascii=False))
    for v in violations[:10]:
        print("VIOLATION", v["rule"], "|", v["text"][:200])


if __name__ == "__main__":
    main()
