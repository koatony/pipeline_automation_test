"""Test coverage of a schedule's draft rules. No LLM involved.

Reads the schema, test_cases/<schedule>/cases.json and the latest test_run.json
(run `run_tests.py <schedule>` first), and lists which rules no test case covers.

Coverage definitions (same as prompts/verify_agent.md):
  result_field   covered when some case asserts it under expected.result_fields.
  derived_object covered when some case asserts it under expected.derived_objects, or a
                 covered result_field / derived_object depends on it (directly or indirectly).
  validation     covered when some case asserts is_blocked: true or has_warning: true and the
                 code actually issued that validation's code in that case.

Usage:
  python3 coverage.py <schedule>          summary + untested ids, writes verify_reports/<schedule>/coverage.json
  python3 coverage.py <schedule> --detail also list which cases cover each rule
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("schedule")
    ap.add_argument("--detail", action="store_true")
    args = ap.parse_args()
    s = args.schedule

    schema_dir = os.path.join(ROOT, "docs", "how_to_fill_forms_docs", s)
    schemas = sorted(f for f in os.listdir(schema_dir) if f.startswith("schema_v") and f.endswith(".json"))
    if not schemas:
        sys.exit(f"no schema_v*.json in {schema_dir}")
    schema = load(os.path.join(schema_dir, schemas[-1]))
    cases = load(os.path.join(ROOT, "test_cases", s, "cases.json"))["cases"]
    run_path = os.path.join(ROOT, "verify_reports", s, "test_run.json")
    if not os.path.exists(run_path):
        sys.exit(f"{run_path} not found; run run_tests.py {s} first")
    run = {r["id"]: r for r in load(run_path)["cases"]}

    stale = [c["id"] for c in cases if c["id"] not in run]
    covered = {}  # rule id -> list of case ids

    def mark(rule_id, case_id):
        covered.setdefault(rule_id, [])
        if case_id not in covered[rule_id]:
            covered[rule_id].append(case_id)

    for c in cases:
        exp = c.get("expected") or {}
        for sec in ("result_fields", "derived_objects"):
            for fid in (exp.get(sec) or {}):
                mark(fid, c["id"])
        if exp.get("is_blocked") is True or exp.get("has_warning") is True:
            issued = {i.get("code") for i in (run.get(c["id"], {}).get("validation_issues") or [])}
            for v in schema["validations"]:
                if v["id"] in issued:
                    mark(v["id"], c["id"])

    # Propagate coverage upstream through depends_on.derived_objects.
    deps = {o["id"]: (o.get("depends_on") or {}).get("derived_objects", [])
            for o in schema["derived_objects"] + schema["result_fields"]}
    frontier = [r for r in covered if r in deps]
    while frontier:
        rid = frontier.pop()
        for d in deps.get(rid, []):
            if d not in covered:
                frontier.append(d)
            for cid in covered[rid]:
                mark(d, cid)

    groups = {
        "result_fields": [o["id"] for o in schema["result_fields"]],
        "derived_objects": [o["id"] for o in schema["derived_objects"]],
        "validations": [v["id"] for v in schema["validations"]],
    }
    report = {
        "schedule": s,
        "schema": schemas[-1],
        "cases": len(cases),
        "cases_missing_from_test_run": stale,
        "summary": {g: {"total": len(ids), "covered": sum(1 for i in ids if i in covered)}
                    for g, ids in groups.items()},
        "untested_rules": [i for ids in groups.values() for i in ids if i not in covered],
        "covered_by": {i: covered.get(i, []) for ids in groups.values() for i in ids},
    }
    out = os.path.join(ROOT, "verify_reports", s, "coverage.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print(json.dumps({k: report[k] for k in ("summary", "untested_rules", "cases_missing_from_test_run")},
                     ensure_ascii=False))
    if args.detail:
        for i, cids in report["covered_by"].items():
            print(f"{i}: {len(cids)} {' '.join(cids[:8])}{' …' if len(cids) > 8 else ''}")


if __name__ == "__main__":
    main()
