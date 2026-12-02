"""Check each suite was written by its own agent: every case title in cases.json must appear in that
agent's transcript (its Write/Bash inputs). Also flags identical suites across sandboxes.
Usage: python3 scripts/provenance.py <label>=<transcript> ..."""
import hashlib, json, os, sys
EXP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
hashes = {}
for arg in sys.argv[1:]:
    label, tr = arg.split("=", 1)
    p = os.path.join(EXP, "gen", label, "pipeline_automation_test", "test_cases", "schedule_b", "cases.json")
    raw = open(p, "rb").read()
    hashes.setdefault(hashlib.sha1(raw).hexdigest(), []).append(label)
    cases = json.loads(raw)["cases"]
    text = ""
    for line in open(tr, encoding="utf-8"):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        m = e.get("message") or {}
        if e.get("type") == "assistant" and isinstance(m, dict):
            for c in m.get("content") or []:
                if isinstance(c, dict) and c.get("type") == "tool_use":
                    text += json.dumps(c.get("input"), ensure_ascii=False) + "\n" + json.dumps(c.get("input")) + "\n"
    missing = [c["id"] for c in cases if c["title"] not in text and json.dumps(c["title"])[1:-1] not in text]
    print(f"{label:32} {len(cases):3d} cases, titles not in own transcript: {len(missing)} {missing[:5]}")
for h, labels in hashes.items():
    if len(labels) > 1:
        print("IDENTICAL SUITES:", labels)
