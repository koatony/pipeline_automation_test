"""Run a schedule's parser on fictional documents and compare against expected inputs.

Usage (from the TaxRAG root):
    python pipeline_automation_test/tools/run_parser_tests.py <schedule> [--model NAME] [--only pt_001]
    python pipeline_automation_test/tools/run_parser_tests.py <schedule> --replay   reuse the extracted inputs
        saved in the last parser_run.json (no LLM call); use after changing code, not the parser prompt.

Each case lives in parser_tests/<schedule>/*.json:
    {"id", "title", "fictional": true, "document_context": str, "expected_inputs": {...}}

Only the fields and list-item attributes written in expected_inputs are checked. List items are paired by
their first string attribute (e.g. payer_name), case-insensitive, allowing one name to contain the other.
An optional input that is null/missing counts as its schema when_missing.value (input conventions C-8), so
null and [] are the same for a list whose value is [].

Besides the field comparison, both the expected inputs and the parsed inputs are fed to calculate(), and the
result_fields and the warnings (code + id) are compared, so the report shows which extraction errors change
the form or drop a confirmation prompt.

Sends document text to the configured LLM. Only use fictional documents.
"""
import argparse
import glob
import importlib
import json
import os
import re
import sys
import time
from decimal import Decimal, InvalidOperation

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(ROOT))  # TaxRAG root, so pipeline_automation_test and processors.base_parser import


def camel(schedule):
    return "".join(part.capitalize() for part in schedule.split("_"))


def norm(value):
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float, Decimal)):
        return Decimal(str(value))
    if isinstance(value, str):
        text = value.strip()
        try:
            return Decimal(re.sub(r"[,$\s]", "", text))
        except InvalidOperation:
            return re.sub(r"\s+", " ", text).lower()
    return value


def same(want, got):
    a, b = norm(want), norm(got)
    if isinstance(a, Decimal) and isinstance(b, Decimal):
        return abs(a - b) < Decimal("0.005")
    if isinstance(a, str) and isinstance(b, str):
        return names_match(a, b)  # wording may differ slightly, e.g. "savings" vs "savings account"
    return a == b


def key_of(item):
    for k, v in item.items():
        if isinstance(v, str):
            return k
    return None


def names_match(a, b):
    a, b = str(a or "").strip().lower(), str(b or "").strip().lower()
    return bool(a) and bool(b) and (a in b or b in a)


def compare_list(field, want, got, diffs):
    if want is None or got is None:
        if want != got:
            diffs.append({"field": field, "expected": want, "actual": got, "problem": "null vs list"})
        return
    if not isinstance(got, list):
        diffs.append({"field": field, "expected": want, "actual": got, "problem": "not a list"})
        return
    used = set()
    for index, item in enumerate(want):
        k = key_of(item)
        match = None
        for j, cand in enumerate(got):
            if j not in used and isinstance(cand, dict) and k and names_match(item[k], cand.get(k)):
                match = j
                break
        if match is None:
            diffs.append({"field": f"{field}[{index}]", "expected": item, "actual": None,
                          "problem": "item not extracted"})
            continue
        used.add(match)
        for attr, value in item.items():
            actual = got[match].get(attr, "<missing>")
            if attr == k:
                continue
            if not same(value, actual):
                diffs.append({"field": f"{field}[{item[k]}].{attr}", "expected": value, "actual": actual,
                              "problem": "value"})
    for j, cand in enumerate(got):
        if j not in used:
            diffs.append({"field": f"{field}[extra]", "expected": None, "actual": cand, "problem": "extra item"})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("schedule")
    parser.add_argument("--model")
    parser.add_argument("--only")
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()

    paths = sorted(glob.glob(os.path.join(ROOT, "parser_tests", args.schedule, "*.json")))
    cases = [json.load(open(p, encoding="utf-8")) for p in paths]
    if args.only:
        cases = [c for c in cases if c["id"] == args.only]
    if any(not c.get("fictional") for c in cases):
        sys.exit("refusing to send a case not marked fictional: true")

    parser_cls = getattr(importlib.import_module(f"pipeline_automation_test.parsers.{args.schedule}"),
                         f"{camel(args.schedule)}LLMParser")
    calculate = importlib.import_module(f"pipeline_automation_test.processors.{args.schedule}").calculate
    out_dir = os.path.join(ROOT, "verify_reports", args.schedule)
    out_path = os.path.join(out_dir, "parser_run.json")
    saved = {}
    if args.replay:
        saved = {r["id"]: r for r in json.load(open(out_path, encoding="utf-8"))["cases"] if "extracted_inputs" in r}
        llm = None
    else:
        llm = parser_cls(model_name=args.model) if args.model else parser_cls()

    schema = json.load(open(parser_cls.get_schema_path(parser_cls.__new__(parser_cls)), encoding="utf-8"))
    fallback = {i["id"]: i["when_missing"]["value"] for i in schema["inputs"]
                if isinstance(i.get("when_missing"), dict) and "value" in i["when_missing"]}

    def fill(field, value):
        return fallback.get(field, value) if value in (None, "<missing>") else value

    def warnings(calc):
        return sorted(f"{i.get('code')}:{i.get('id')}" for i in (calc.get("validation_issues") or [])
                      if i.get("severity") == "warning")

    records, totals = [], {"cases": 0, "fields_checked": 0, "field_diffs": 0, "result_diffs": 0,
                           "warning_diffs": 0, "errors": 0}
    for case in cases:
        totals["cases"] += 1
        record = {"id": case["id"], "title": case.get("title"),
                  "model": saved.get(case["id"], {}).get("model") if args.replay else llm.model_name}
        started = time.time()
        try:
            if args.replay:
                if case["id"] not in saved:
                    raise KeyError("no saved extraction for this case; run without --replay")
                extracted, raw = saved[case["id"]]["extracted_inputs"], saved[case["id"]].get("llm_raw_out")
                record["replayed"] = True
            else:
                extracted, _prompt, raw = llm.parse(case["document_context"])
        except Exception as exc:  # noqa: BLE001
            record["error"] = f"{type(exc).__name__}: {exc}"
            totals["errors"] += 1
            records.append(record)
            print(f"ERROR {case['id']}: {record['error']}")
            continue
        record["seconds"] = round(time.time() - started, 1)
        record["usage"] = saved[case["id"]].get("usage") if args.replay else getattr(llm, "last_usage", None)
        record["extracted_inputs"] = extracted
        record["llm_raw_out"] = raw

        diffs = []
        for field, want in case["expected_inputs"].items():
            got = extracted.get(field, "<missing>") if isinstance(extracted, dict) else "<no dict>"
            want, got = fill(field, want), fill(field, got)
            if isinstance(want, list) or (want is None and field.endswith(("_entries", "_list"))):
                compare_list(field, want, got if got != "<missing>" else None, diffs)
                totals["fields_checked"] += sum(len(i) for i in (want or [])) or 1
            else:
                totals["fields_checked"] += 1
                if not same(want, got):
                    diffs.append({"field": field, "expected": want, "actual": got, "problem": "value"})
        record["field_diffs"] = diffs
        totals["field_diffs"] += len(diffs)

        want_calc = calculate(case["expected_inputs"], None)
        got_calc = calculate(extracted if isinstance(extracted, dict) else {}, None)
        result_diffs = []
        if want_calc.get("is_blocked") != got_calc.get("is_blocked"):
            result_diffs.append({"id": "is_blocked", "expected": want_calc.get("is_blocked"),
                                 "actual": got_calc.get("is_blocked")})
        for rid, value in (want_calc.get("result_fields") or {}).items():
            actual = (got_calc.get("result_fields") or {}).get(rid)
            if norm(value) != norm(actual) and not same(value, actual):
                result_diffs.append({"id": rid, "expected": value, "actual": actual})
        record["result_diffs"] = result_diffs
        record["parsed_validation_issues"] = got_calc.get("validation_issues")
        want_w, got_w = warnings(want_calc), warnings(got_calc)
        warning_diffs = ([{"missing": w} for w in want_w if w not in got_w]
                         + [{"extra": w} for w in got_w if w not in want_w])
        record["warnings_expected"], record["warnings_actual"] = want_w, got_w
        record["warning_diffs"] = warning_diffs
        totals["warning_diffs"] += len(warning_diffs)
        totals["result_diffs"] += len(result_diffs)
        records.append(record)

        print(f"{case['id']} ({record['seconds']}s): {len(diffs)} field diff(s), "
              f"{len(result_diffs)} result diff(s), {len(warning_diffs)} warning diff(s)")
        for d in diffs:
            print(f"    FIELD  {d['field']}: expected {d['expected']!r} got {d['actual']!r}")
        for d in result_diffs:
            print(f"    RESULT {d['id']}: expected {d['expected']!r} got {d['actual']!r}")
        for d in warning_diffs:
            print(f"    WARN   {'missing' if 'missing' in d else 'extra'} {d.get('missing') or d.get('extra')}")

    os.makedirs(out_dir, exist_ok=True)
    json.dump({"schedule": args.schedule, "summary": totals, "cases": records},
              open(out_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False, default=str)
    print(json.dumps(totals))
    print(f"report: {os.path.relpath(out_path, ROOT)}")


if __name__ == "__main__":
    main()
