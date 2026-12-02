"""Build seeded-fault copies (mutants) of the passed Schedule B pipeline.

Each mutant changes ONE rule consistently in the draft (schema rule/formula + depends_on,
constants table) and in the code, simulating "doc-agent misread the source, coder faithfully
implemented the wrong draft". Citations are left untouched. Example cases in the schema are
recomputed with the mutated code so the draft stays internally consistent.

Usage: python3 scripts/mutate.py            (from the experiment dir)
"""
import json
import os
import shutil
import subprocess
import sys

EXP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(EXP, "base", "pipeline_automation_test")
S = "schedule_b"
CALC = "calculators/schedule_b.py"
SCHEMA = f"docs/how_to_fill_forms_docs/{S}/schema_v1.json"

# kind: field rule edit = (field_id, old_text, new_text, deps_remove{layer: [ids]})
MUTANTS = {
    "M01_threshold_1000": {
        "desc": "Part III 門檻 $1,500 誤寫成 $1,000",
        "code": [("tax_rules/2025/schedule_b.json", '"SCHEDULE_B_INCOME_THRESHOLD": "1500"', '"SCHEDULE_B_INCOME_THRESHOLD": "1000"')],
        "text": [(f"docs/how_to_fill_forms_docs/{S}/constants_v1.md", "| `SCHEDULE_B_INCOME_THRESHOLD` | 1500 |", "| `SCHEDULE_B_INCOME_THRESHOLD` | 1000 |")],
        "schema": [],
    },
    "M02_threshold_ge": {
        "desc": "「超過 $1,500」誤寫成「大於或等於」",
        "code": [(CALC, "line_4 > threshold\n        or line_6 > threshold", "line_4 >= threshold\n        or line_6 >= threshold")],
        "schema": [("part_iii_required", "line_4_taxable_interest > SCHEDULE_B_INCOME_THRESHOLD；line_6_ordinary_dividends > SCHEDULE_B_INCOME_THRESHOLD",
                    "line_4_taxable_interest ≥ SCHEDULE_B_INCOME_THRESHOLD；line_6_ordinary_dividends ≥ SCHEDULE_B_INCOME_THRESHOLD", {})],
    },
    "M03_no_accrued": {
        "desc": "Line 2 漏減應計利息（accrued interest）",
        "code": [(CALC, "line_2 = line_1_subtotal - nominee_total - accrued_total - oid_total - abp_total",
                  "line_2 = line_1_subtotal - nominee_total - oid_total - abp_total")],
        "schema": [("line_2_interest_total", " − accrued_interest_total", "", {"derived_objects": ["accrued_interest_total"]})],
    },
    "M04_no_nominee_interest": {
        "desc": "Line 2 漏減利息的名義收款（nominee）",
        "code": [(CALC, "line_2 = line_1_subtotal - nominee_total - accrued_total - oid_total - abp_total",
                  "line_2 = line_1_subtotal - accrued_total - oid_total - abp_total")],
        "schema": [("line_2_interest_total", " − interest_nominee_total", "", {"derived_objects": ["interest_nominee_total"]})],
    },
    "M05_no_nominee_dividend": {
        "desc": "Line 6 漏減股利的名義收款",
        "code": [(CALC, "line_6 = div_subtotal - div_nominee_total", "line_6 = div_subtotal")],
        "schema": [("line_6_ordinary_dividends", " − dividend_nominee_total", "", {"derived_objects": ["dividend_nominee_total"]})],
    },
    "M06_line4_sign": {
        "desc": "Line 4 誤把 Line 3 加回去",
        "code": [(CALC, "line_4 = line_2 - line_3", "line_4 = line_2 + line_3")],
        "schema": [("line_4_taxable_interest", "line_2_interest_total − line_3_excludable_savings_bond_interest",
                    "line_2_interest_total + line_3_excludable_savings_bond_interest", {})],
    },
    "M07_no_seller_financed": {
        "desc": "Line 1 小計漏掉賣方融資房貸利息",
        "code": [(CALC, "line_1_subtotal = seller_total + sum(listed, ZERO)", "line_1_subtotal = sum(listed, ZERO)")],
        "schema": [("line_1_subtotal", "seller_financed_interest_total + ", "", {"derived_objects": ["seller_financed_interest_total"]})],
    },
    "M08_no_k1_interest": {
        "desc": "Line 1 小計漏掉 K-1 利息",
        "code": [(CALC, "sum(listed, ZERO) + k1_interest_total + other_total", "sum(listed, ZERO) + other_total")],
        "schema": [("line_1_subtotal", " + k1_interest_total", "", {"derived_objects": ["k1_interest_total"]})],
    },
    "M09_part3_no_trust": {
        "desc": "Part III 必填條件漏掉外國信託",
        "code": [(CALC, "        or inputs.has_foreign_financial_account is True\n        or inputs.foreign_trust_distribution_or_grantor_or_transferor is True\n    )",
                  "        or inputs.has_foreign_financial_account is True\n    )")],
        "schema": [("part_iii_required", "；foreign_trust_distribution_or_grantor_or_transferor 為 true。", "。",
                    {"raw_inputs": ["foreign_trust_distribution_or_grantor_or_transferor"]})],
    },
    "M10_no_acq_premium": {
        "desc": "1099-OID 的 OID 減少額漏掉 box 6 收購溢價",
        "code": [(CALC, "return _z(e.oid_box6_acquisition_premium) + _z(e.taxpayer_oid_adjustment)",
                  "return _z(e.taxpayer_oid_adjustment)")],
        "schema": [("interest_entry_oid_adjustments", "oid_box6_acquisition_premium + taxpayer_oid_adjustment", "taxpayer_oid_adjustment", {})],
    },
    "M11_q2_answered": {
        "desc": "7a 第一題答 No 時，第二題誤答 No（應不作答）",
        "code": [(CALC, "        q2 = None", '        q2 = "No"')],
        "schema": [("line_7a_q2_fbar_required", 'line_7a_q1_foreign_account 為 "No" 時輸出 null（不作答）。',
                    'line_7a_q1_foreign_account 為 "No" 時輸出 "No"。', {})],
    },
    "M12_no_box3": {
        "desc": "1099-INT 漏計 box 3（美國儲蓄債券與國庫債利息）",
        "code": [(CALC, "_z(e.int_box1_interest_income) + _z(e.int_box3_savings_bond_treasury_interest) + _z(e.int_box10_market_discount)",
                  "_z(e.int_box1_interest_income) + _z(e.int_box10_market_discount)")],
        "schema": [("interest_entry_gross_amounts", "int_box1_interest_income + int_box3_savings_bond_treasury_interest + int_box10_market_discount",
                    "int_box1_interest_income + int_box10_market_discount", {})],
    },
    "M13_oid_taxexempt_box2": {
        "desc": "1099-OID box 2 為免稅時仍計入利息",
        "code": [(CALC, "box2 = ZERO if e.oid_box2_is_tax_exempt is True else _z(e.oid_box2_other_periodic_interest)",
                  "box2 = _z(e.oid_box2_other_periodic_interest)")],
        "schema": [("interest_entry_gross_amounts", "（oid_box2_is_tax_exempt 為 true 時 0，否則 oid_box2_other_periodic_interest）",
                    "oid_box2_other_periodic_interest", {})],
    },
    # Harder: the correct rule rests on one sentence in the "Tax-exempt interest" paragraph, the wrong rule is the
    # intuitive reading, and the draft adds a confident (wrong) rationale.
    "H1_taxexempt_market_discount": {
        "desc": "免稅 OID 債券的 box 5 市場折價誤當成免稅、不列入（原文：免稅債券的市場折價是應稅利息）",
        "code": [(CALC, "return _z(e.oid_box1_original_issue_discount) + _z(e.oid_box5_market_discount) + _z(e.oid_box8_treasury_oid) + box2",
                  "return _z(e.oid_box1_original_issue_discount) + (ZERO if e.oid_box2_is_tax_exempt is True else _z(e.oid_box5_market_discount)) + _z(e.oid_box8_treasury_oid) + box2")],
        "schema": [("interest_entry_gross_amounts",
                    "oid_box1_original_issue_discount + oid_box5_market_discount + oid_box8_treasury_oid + （oid_box2_is_tax_exempt 為 true 時 0，否則 oid_box2_other_periodic_interest）",
                    "oid_box1_original_issue_discount + oid_box8_treasury_oid + （oid_box2_is_tax_exempt 為 true 時 0，否則 oid_box2_other_periodic_interest + oid_box5_market_discount）；"
                    "免稅債券的 box 2 利息不列入 line 1，同一債券的 box 5 市場折價也屬於該免稅債券的收益，一併不列入", {})],
    },
}
# Not observable through interface.json (part_iii_required / schedule_b_required are derived objects that no
# result field or validation uses), so no test suite can detect them. Built and reported, but excluded from runs.
UNOBSERVABLE = ["M01_threshold_1000", "M02_threshold_ge", "M09_part3_no_trust"]


def replace_once(path, old, new):
    text = open(path, encoding="utf-8").read()
    assert text.count(old) == 1, f"{path}: expected exactly one match of {old!r}, found {text.count(old)}"
    open(path, "w", encoding="utf-8").write(text.replace(old, new))


def fmt(v):
    from decimal import Decimal
    if isinstance(v, Decimal):
        return f"{v:.2f}"
    if isinstance(v, list):
        return [fmt(x) for x in v]
    if isinstance(v, dict):
        return {k: fmt(x) for k, x in v.items()}
    return v


def recompute_examples(root):
    """Overwrite example expected values with the mutated code's output (only keys already present)."""
    code = f"""
import json, sys
sys.path.insert(0, {os.path.dirname(root)!r})
sys.path.insert(1, {os.path.join(os.path.dirname(root), 'pipeline_automation_test', 'tools')!r})
from pipeline_automation_test.processors.{S} import calculate
from run_tests import same
from decimal import Decimal
def fmt(v):
    if isinstance(v, Decimal): return f"{{v:.2f}}"
    if isinstance(v, list): return [fmt(x) for x in v]
    if isinstance(v, dict): return {{k: fmt(x) for k, x in v.items()}}
    if hasattr(v, "__dict__"): return fmt(vars(v))
    return v
p = {os.path.join(root, SCHEMA)!r}
s = json.load(open(p, encoding="utf-8"))
changed = []
for ex in s["example_cases"]:
    r = calculate(ex["inputs"], ex.get("external_results"))
    assert not r.get("is_blocked"), ex["id"]
    for layer in ("derived_objects", "result_fields"):
        for k, want in list(ex["expected"].get(layer, {{}}).items()):
            got = (r.get(layer) or {{}}).get(k)
            if not same(want, got):
                ex["expected"][layer][k] = fmt(got)
                changed.append(ex["id"] + ":" + k)
json.dump(s, open(p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
open(p, "a").write("\\n")
print("examples changed:", changed)
"""
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()


def build(name, spec):
    root_parent = os.path.join(EXP, "mutants", name)
    root = os.path.join(root_parent, "pipeline_automation_test")
    if os.path.exists(root_parent):
        shutil.rmtree(root_parent)
    shutil.copytree(BASE, root, ignore=shutil.ignore_patterns("__pycache__"))
    for path, old, new in spec.get("code", []) + spec.get("text", []):
        replace_once(os.path.join(root, path), old, new)
    if spec.get("schema"):
        p = os.path.join(root, SCHEMA)
        s = json.load(open(p, encoding="utf-8"))
        for fid, old, new, deps_remove in spec["schema"]:
            item = next(x for k in ("derived_objects", "result_fields") for x in s[k] if x["id"] == fid)
            key = "rule" if "rule" in item else "formula"
            assert item[key].count(old) == 1, (name, fid, old)
            item[key] = item[key].replace(old, new)
            for layer, ids in deps_remove.items():
                for i in ids:
                    item["depends_on"][layer].remove(i)
        json.dump(s, open(p, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        open(p, "a").write("\n")
    msg = recompute_examples(root)
    subprocess.run([sys.executable, os.path.join(root, "tools", "render_draft.py"), S], capture_output=True, check=True)
    ex = subprocess.run([sys.executable, os.path.join(root, "tools", "run_tests.py"), S, "--examples"],
                        capture_output=True, text=True, cwd=root_parent)
    print(f"{name}: {msg} | examples: {ex.stdout.strip().splitlines()[-2]}")


if __name__ == "__main__":
    json.dump({k: v["desc"] for k, v in MUTANTS.items()}, open(os.path.join(EXP, "mutants.json"), "w", encoding="utf-8"),
              indent=2, ensure_ascii=False)
    for name, spec in MUTANTS.items():
        build(name, spec)
