"""Run one test suite against the base (correct) code and every mutant.

detected : some case passes on base and fails on the mutant (the suite caught the seeded fault)
copied   : some case fails on base and passes on the mutant (the suite encoded the seeded fault)

Usage: python3 scripts/evaluate.py <cases.json> --label <name> [--mutants M03,M04,...]
Writes results/<label>.json and prints a table.
"""
import argparse
import json
import os
import subprocess
import sys

EXP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = "schedule_b"
sys.path.insert(0, os.path.join(EXP, "scripts"))
from mutate import MUTANTS, UNOBSERVABLE  # noqa: E402


def run(root_parent, cases):
    """Return ({case_id: outcome}, lint_invalid_count) for a suite on one code copy."""
    tool = os.path.join(root_parent, "pipeline_automation_test", "tools", "run_tests.py")
    out = subprocess.run([sys.executable, tool, S, "--cases", os.path.abspath(cases)],
                         capture_output=True, text=True, cwd=root_parent)
    report = os.path.join(root_parent, "pipeline_automation_test", "verify_reports", S, "test_run.json")
    data = json.load(open(report, encoding="utf-8"))
    return {c["id"]: c["outcome"] for c in data["cases"]}, data["summary"]["invalid_cases"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cases")
    ap.add_argument("--label", required=True)
    ap.add_argument("--mutants", help="comma-separated mutant names (default: all observable)")
    a = ap.parse_args()
    names = a.mutants.split(",") if a.mutants else [m for m in MUTANTS if m not in UNOBSERVABLE]

    base, invalid = run(os.path.join(EXP, "base"), a.cases)
    result = {"label": a.label, "cases_file": a.cases, "n_cases": len(base), "invalid_cases": invalid,
              "base_passed": sum(o == "passed" for o in base.values()), "mutants": {}}
    for name in names:
        mut, _ = run(os.path.join(EXP, "mutants", name), a.cases)
        killers = [c for c in base if base[c] == "passed" and mut.get(c) != "passed"]
        copiers = [c for c in base if base[c] != "passed" and mut.get(c) == "passed"]
        result["mutants"][name] = {"detected": bool(killers), "killers": killers, "copied": copiers}

    os.makedirs(os.path.join(EXP, "results"), exist_ok=True)
    json.dump(result, open(os.path.join(EXP, "results", f"{a.label}.json"), "w", encoding="utf-8"),
              indent=2, ensure_ascii=False)
    det = sum(m["detected"] for m in result["mutants"].values())
    print(f"{a.label}: {result['n_cases']} cases ({invalid} invalid), base passed {result['base_passed']}, "
          f"detected {det}/{len(names)}")
    for name, m in result["mutants"].items():
        print(f"  {name:26} {'DETECTED' if m['detected'] else 'missed  '} killers={len(m['killers']):2d} "
              f"copied={m['copied']}")


if __name__ == "__main__":
    main()
