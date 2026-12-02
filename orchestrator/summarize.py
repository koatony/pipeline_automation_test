"""Summarize a run: LLM calls / tokens / tool calls per agent and per stage, plus changelog and state.

Usage (from TaxRAG root):
  python3 pipeline_automation_test/orchestrator/summarize.py <run-dir> --schedule schedule_b [--write]
"""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

P = Path(__file__).resolve().parents[1]
FIELDS = ["sessions", "calls", "retries", "tool_calls", "denied", "loop_warnings", "prompt_tokens", "output_tokens",
          "thought_tokens", "total_tokens", "duration_s"]


def load(path):
    return [json.loads(l) for l in open(path, encoding="utf-8")] if path.exists() else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--schedule", default="schedule_b")
    ap.add_argument("--write", action="store_true", help="also write summary.json into the run dir")
    a = ap.parse_args()
    run = Path(a.run_dir)
    sessions = load(run / "sessions.jsonl")
    tools = load(run / "tools.jsonl")

    by_role, by_stage = defaultdict(Counter), defaultdict(Counter)
    for s in sessions:
        for bucket in (by_role[s["role"]], by_stage[f'r{s["round"]}:{s["stage"]}']):
            bucket["sessions"] += 1
            for k in FIELDS[1:]:
                bucket[k] += s.get(k, 0) or 0
    total = Counter()
    for c in by_role.values():
        total.update(c)
    tool_names = Counter((t["role"], t["tool"]) for t in tools)

    cl = load(P / "changelog" / f"{a.schedule}.jsonl")
    state_p = P / "state" / f"{a.schedule}.json"
    state = json.load(open(state_p)) if state_p.exists() else {}

    out = {
        "total": dict(total),
        "by_agent": {k: dict(v) for k, v in by_role.items()},
        "by_stage": {k: dict(v) for k, v in by_stage.items()},
        "tool_usage": {f"{r}.{n}": c for (r, n), c in sorted(tool_names.items())},
        "changelog": {"entries": len(cl), "by_actor": dict(Counter(e["actor"] for e in cl)),
                      "by_round": dict(sorted(Counter(e["round"] for e in cl).items()))},
        "state": {k: state.get(k) for k in ("round", "max_rounds", "stage", "status")},
        "sessions": [{k: s.get(k) for k in ("session", "stage", "round", "calls", "tool_calls", "denied",
                                             "total_tokens", "duration_s", "end_reason")} for s in sessions],
    }
    if a.write:
        json.dump(out, open(run / "summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print(f"{'agent':<8}" + "".join(f"{k:>14}" for k in FIELDS))
    for r, c in list(by_role.items()) + [("TOTAL", total)]:
        print(f"{r:<8}" + "".join(f"{c.get(k, 0):>14,}" for k in FIELDS))
    print("\nstages:")
    for k, c in by_stage.items():
        print(f"  {k:<22} calls={c['calls']:<4} tools={c['tool_calls']:<4} denied={c['denied']:<3} tokens={c['total_tokens']:,}")
    print(f"\nchangelog: {out['changelog']}")
    print(f"state: {out['state']}")


if __name__ == "__main__":
    main()
