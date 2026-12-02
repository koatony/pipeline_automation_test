"""Write test_cases/<schedule>/interface.json: what goes in and what comes out, with no rules.

This is the only thing test-agent is given besides the IRS sources, so it can write cases
that fit calculate() without ever seeing how the draft says to compute anything.

  python3 export_interface.py <schedule>
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python3 export_interface.py <schedule>")
    schedule = sys.argv[1]
    schema = json.load(open(os.path.join(ROOT, "docs", "how_to_fill_forms_docs", schedule, "schema_v1.json"),
                            encoding="utf-8"))
    external = []
    for layer in ("derived_objects", "result_fields"):
        for entry in schema[layer]:
            if entry.get("provenance") == "external_dependency":
                for name in entry["depends_on"]["external_dependencies"]:
                    external.append({"name": name, "feeds": entry["id"],
                                     "expected_schema": entry.get("expected_schema"),
                                     "value_used_when_not_supplied": entry.get("placeholder_default")})
    interface = {
        "schedule": schedule,
        "supported_tax_years": schema["supported_tax_years"],
        "inputs": [dict({k: i[k] for k in ("id", "type", "required", "source_kind", "description")},
                        **({"when_missing": {k: v for k, v in i["when_missing"].items()
                                             if k in ("value", "third_party_form", "confirm_when", "question")}}
                           if isinstance(i.get("when_missing"), dict) else {}))
                   for i in schema["inputs"]],
        "result_fields": [{"id": r["id"], "type": r["type"]} for r in schema["result_fields"]],
        "external_results": external,
        "output_conventions": [
            "Money is a string with two decimals, e.g. \"150.00\".",
            "Booleans, strings and lists of strings are returned as is. A field can be null only if its type includes null.",
            "When is_blocked is true only is_blocked is checked; result_fields are not compared.",
            "Besides blocking, the system can return warnings: the result is still calculated but the user is told to check something. A test can assert has_warning true/false; which warning it is is not checked. A test that asserts has_warning true without is_blocked passes whether the system warns or blocks; a test that omits is_blocked otherwise expects not blocked.",
            "Lists of strings are compared ignoring order.",
            "An optional input left out, null, or equal to its when_missing.value all give the same result: the system calculates with when_missing.value. If confirm_when is not 'never' and holds ('always', or the condition is true), the system also adds a warning asking the taxpayer to confirm (has_warning).",
        ],
    }
    out_dir = os.path.join(ROOT, "test_cases", schedule)
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "interface.json")
    json.dump(interface, open(out_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(f"wrote {os.path.relpath(out_path, ROOT)}: {len(interface['inputs'])} inputs, "
          f"{len(interface['result_fields'])} result fields, {len(external)} external value(s)")


if __name__ == "__main__":
    main()
