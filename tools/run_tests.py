"""Run a schedule's calculate() against test cases and compare. No LLM involved.

Usage (from anywhere):
  python3 run_tests.py <schedule>               run test_cases/<schedule>/cases.json   -> test_run.json
  python3 run_tests.py <schedule> --examples    run the draft's own example_cases      -> example_run.json
  python3 run_tests.py <schedule> --lint-only   only check that cases.json is well formed
  python3 run_tests.py <schedule> --cases PATH  use another cases file
"""
import argparse
import ast
import importlib
import json
import os
import re
import sys
import traceback
from decimal import Decimal, InvalidOperation

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(ROOT))  # TaxRAG root, so pipeline_automation_test.* resolves

NUMERIC = re.compile(r"\s*-?\d[\d,]*(\.\d+)?\s*")
ALLOWED_CALLS = {"min": min, "max": max, "abs": abs}
BASES = ("cited", "pretrained_knowledge")

# 查 Test-Agent 出的題目算式有沒有手滑算錯。
def evaluate(expr):
    """Evaluate a plain arithmetic expression with Decimal. Rejects anything else."""
    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) \
                and not isinstance(node.value, bool):
            return Decimal(str(node.value))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            value = walk(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            return left / right
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                and node.func.id in ALLOWED_CALLS and not node.keywords:
            return ALLOWED_CALLS[node.func.id](*[walk(a) for a in node.args])
        raise ValueError(f"unsupported expression element: {ast.dump(node)[:60]}")

    # Commas are argument separators (min/max); numbers must not use thousands separators.
    return walk(ast.parse(expr, mode="eval"))


def normalize(value):
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float, Decimal)):
        return Decimal(str(value))
    if isinstance(value, str):
        if NUMERIC.fullmatch(value):
            return Decimal(value.replace(",", "").strip())
        return value.strip()
    if isinstance(value, list):
        items = [normalize(v) for v in value]
        if all(not isinstance(v, (list, dict)) for v in items):
            return sorted(items, key=lambda v: (str(type(v)), str(v)))
        return items
    if isinstance(value, dict):
        return {k: normalize(v) for k, v in value.items()}
    return value


def same(expected, actual):
    return normalize(expected) == normalize(actual)


def lint_cases(cases, schema):
    """Return {case_id: [problems]} for test-agent cases. A case with problems is not run."""
    input_ids = {i["id"] for i in schema["inputs"]}
    result_ids = {r["id"] for r in schema["result_fields"]}
    problems, seen = {}, set()
    for index, case in enumerate(cases):
        cid = case.get("id") or f"#{index}"
        found = []
        # 檢查重複的題目ID
        if cid in seen:
            found.append("duplicate case id")
        seen.add(cid)
        
        # 對齊 schema 確保 "inputs", "expected", "derivations" 存在
        for key in ("inputs", "expected", "derivations"):
            if key not in case:
                found.append(f"missing key '{key}'")
        for key in case.get("inputs", {}):
            if key not in input_ids:
                found.append(f"unknown input '{key}'")
        
        expected = case.get("expected", {})
        fields = expected.get("result_fields", {})
        for key in fields:
            if key not in result_ids:
                found.append(f"expected.result_fields has unknown id '{key}'")
        
        derivations = {d.get("id"): d for d in case.get("derivations", [])}
        
        # 檢查警示標籤是不是合格的布林值
        if "has_warning" in expected and not isinstance(expected["has_warning"], bool):
            found.append("expected.has_warning must be true or false")
        
        # 沒有任何預期return 也沒有block 也沒有warning 就顯示為爛題目
        needed = list(fields) + (["is_blocked"] if expected.get("is_blocked") else []) \
            + (["has_warning"] if "has_warning" in expected else [])
        if not needed:
            found.append("asserts nothing")
        
        # 逐一檢查每個output 的推論過程是否有誤
        for key in needed:
            # 例如 key就是line1, derivatation 就是line1的推論過程
            derivation = derivations.get(key)
            if derivation is None:
                found.append(f"no derivation for '{key}'")
                continue
            if derivation.get("basis") not in BASES:
                found.append(f"derivation '{key}': basis must be one of {BASES}")
            if derivation.get("basis") == "cited" and not derivation.get("citation"):
                found.append(f"derivation '{key}': cited but no citation")
            steps = derivation.get("steps") or []
            if not steps:
                found.append(f"derivation '{key}': no steps")
            last = None
            for number, step in enumerate(steps, 1):
                # 如果這一步沒有數學算式（例如某些步驟只是純文字備註），那就跳過不驗算
                if step.get("expr") is None:
                    continue
                try:
                    computed = evaluate(str(step["expr"]))
                    stated = Decimal(str(step.get("value")).replace(",", ""))

                    # 比對「電腦算出來的」vs「考官自己寫的」！  
                    if abs(computed - stated) >= Decimal("0.005"):
                        found.append(f"derivation '{key}' step {number}: {step['expr']} = {computed}, "
                                     f"but the step says {step.get('value')}")
                    last = stated
                except (ValueError, SyntaxError, InvalidOperation, ZeroDivisionError) as exc:
                    found.append(f"derivation '{key}' step {number}: cannot evaluate ({exc})")
            target = fields.get(key)
            if last is not None and isinstance(normalize(target), Decimal) \
                    and abs(last - normalize(target)) >= Decimal("0.005"):
                found.append(f"derivation '{key}': last step gives {last} but expected value is {target}")
        if found:
            problems[cid] = found
    return problems


def run_case(calculate, case, bases):
    
    record = {"id": case.get("id"), "title": case.get("title"), "fields": [], "error": None}
    try:
        # Coder-Agent 寫在 processors/schedule_b.py 裡面的 calculate() 函式
        result = calculate(case.get("inputs", {}), case.get("external_results"))
    except Exception:  # noqa: BLE001 - any crash in generated code is a finding
        record["error"] = traceback.format_exc(limit=4)
        return record
    
    expected = case.get("expected", {})
    checks = []
    issues = result.get("validation_issues") or []
    # A case that writes only has_warning: true means "the system must flag this, blocking or warning";
    # it does not assert is_blocked. Otherwise an omitted is_blocked means "not blocked".
    if "is_blocked" in expected or expected.get("has_warning") is not True:
        checks.append(("is_blocked", bool(expected.get("is_blocked", False)), result.get("is_blocked")))
    if "has_warning" in expected:
        # Only presence is checked, never which code; tests do not know the draft's codes.
        if expected["has_warning"]:
            flagged = any(i.get("severity") in ("warning", "blocking") for i in issues)
        else:
            flagged = any(i.get("severity") == "warning" for i in issues)
        checks.append(("has_warning", expected["has_warning"], flagged))
    # 遍歷最終結果 (result_fields) 與中間衍生運算 (derived_objects)
    for layer in ("result_fields", "derived_objects"):
        for key, value in expected.get(layer, {}).items():
            # 取出預期值與實際算出的值；若程式漏算該欄位則標記為 "<missing>"
            checks.append((key, value, (result.get(layer) or {}).get(key, "<missing>")))
    for key, want, got in checks:
        record["fields"].append({"id": key, "expected": want, "actual": got, "match": same(want, got),
                                 "basis": bases.get(key)})
    record["validation_issues"] = result.get("validation_issues")
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("schedule")
    parser.add_argument("--examples", action="store_true")
    parser.add_argument("--lint-only", action="store_true")
    parser.add_argument("--cases")
    args = parser.parse_args()

    schema_path = os.path.join(ROOT, "docs", "how_to_fill_forms_docs", args.schedule, "schema_v1.json")
    schema = json.load(open(schema_path, encoding="utf-8"))
    if args.examples:
        cases, invalid, kind = schema.get("example_cases", []), {}, "examples"
    else:
        path = args.cases or os.path.join(ROOT, "test_cases", args.schedule, "cases.json")
        cases = json.load(open(path, encoding="utf-8"))["cases"]
        invalid, kind = lint_cases(cases, schema), "tests"

    for cid, found in invalid.items():
        for problem in found:
            print(f"INVALID {cid}: {problem}")
    if args.lint_only:
        print(f"{len(cases)} case(s), {len(invalid)} invalid")
        sys.exit(1 if invalid else 0)

    calculate = importlib.import_module(f"pipeline_automation_test.processors.{args.schedule}").calculate
    records = []
    for case in cases:
        if case.get("id") in invalid:
            continue
        bases = {d.get("id"): d.get("basis") for d in case.get("derivations", [])}
        records.append(run_case(calculate, case, bases))

    summary = {"cases": len(cases), "invalid_cases": len(invalid), "crashed": 0, "passed": 0,
               "hard_fail": 0, "dispute": 0, "example_mismatch": 0}
    for record in records:
        misses = [f for f in record["fields"] if not f["match"]]
        if record["error"]:
            record["outcome"] = "crashed"
        elif not misses:
            record["outcome"] = "passed"
        elif kind == "examples":
            record["outcome"] = "example_mismatch"
        elif any(f["basis"] == "cited" for f in misses):
            record["outcome"] = "hard_fail"
        else:
            record["outcome"] = "dispute"
        summary[record["outcome"]] += 1
        if record["outcome"] != "passed":
            print(f"{record['outcome'].upper():16} {record['id']}: "
                  + (record["error"].strip().splitlines()[-1] if record["error"] else
                     ", ".join(f"{f['id']} expected {f['expected']!r} got {f['actual']!r}" for f in misses)))

    out_dir = os.path.join(ROOT, "verify_reports", args.schedule)
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "example_run.json" if kind == "examples" else "test_run.json")
    report = {"schedule": args.schedule, "kind": kind, "summary": summary,
              "invalid_cases": invalid, "cases": records}
    json.dump(report, open(out_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False, default=str)
    print(json.dumps(summary))
    print(f"report: {os.path.relpath(out_path, ROOT)}")
    blocking = summary["invalid_cases"] + summary["crashed"] + summary["hard_fail"] + summary["example_mismatch"]
    sys.exit(1 if blocking else 0)


if __name__ == "__main__":
    main()
