"""Deterministic checks on a doc-agent draft.

Usage: python3 lint_schema.py <schedule>              (after doc-agent)
       python3 lint_schema.py <schedule> --constants  (after coder-agent: also checks tax_rules JSON)
"""
import json
import os
import re
import sys
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOP_KEYS = ["schedule", "version", "revision", "supported_tax_years", "scope_statement", "sources", "inputs",
            "derived_objects", "missing_source", "out_of_scope", "result_fields", "validations",
            "example_cases"]
DEP_KEYS = ["raw_inputs", "derived_objects", "result_fields", "irs_constants", "external_dependencies"]
INPUT_KEYS = ["id", "type", "required", "source_kind", "description", "typical_source"]
STANDARD_INPUTS = ["taxpayer_name", "taxpayer_ssn", "tax_year"]
PROVENANCE = {"cited", "pretrained_knowledge", "external_dependency"}
# layer name -> key holding the rule text
RULE_LAYERS = {"derived_objects": "rule", "result_fields": "formula", "validations": "condition"}
PROSE_LINE_REF = re.compile(r"(?<![A-Za-z0-9_])Line\s*\d+[a-z]?", re.I)


def load_constant_rows(path):
    rows = []
    for line in open(path, encoding="utf-8"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        match = re.fullmatch(r"`([A-Za-z0-9_]+)`", cells[0]) if cells else None
        if match and len(cells) >= 4:
            rows.append({"id": match.group(1), "value": cells[1], "year": cells[2].strip("`"),
                         "provenance": cells[3].strip("`")})
    return rows


def load_constants(path):
    return {row["id"]: row["provenance"] for row in load_constant_rows(path)}


def as_number(text):
    match = re.search(r"-?\d[\d,]*(?:\.\d+)?", str(text))
    return Decimal(match.group(0).replace(",", "")) if match else None


def is_nontrivial(value):
    """True when an example value actually exercises a rule (not null / zero / false / empty)."""
    if value is None or value is False:
        return False
    if value is True:
        return True
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        number = as_number(value) if re.fullmatch(r"\s*-?[\d,]+(\.\d+)?\s*", value) else None
        return number != 0 if number is not None else bool(value.strip())
    return len(value) > 0


def find_cycle(graph):
    state = {}

    def visit(node, path):
        state[node] = 1
        for nxt in graph.get(node, []):
            if state.get(nxt) == 1:
                return path + [node, nxt]
            if nxt in graph and state.get(nxt) is None:
                found = visit(nxt, path + [node])
                if found:
                    return found
        state[node] = 2
        return None

    for node in graph:
        if state.get(node) is None:
            found = visit(node, [])
            if found:
                return found
    return None


def lint_constants(schedule):
    """Check tax_rules/<year>/<schedule>.json against constants_v1.md (run after coder-agent)."""
    errors = []
    md_path = os.path.join(ROOT, "docs", "how_to_fill_forms_docs", schedule, "constants_v1.md")
    loaded = {}
    for row in load_constant_rows(md_path):
        if not row["year"].isdigit():
            errors.append(f"constant '{row['id']}': applicable_tax_year {row['year']!r} is not a single year")
            continue
        year = int(row["year"])
        rel = os.path.join("tax_rules", str(year), f"{schedule}.json")
        if year not in loaded:
            path = os.path.join(ROOT, rel)
            loaded[year] = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None
            if loaded[year] is None:
                errors.append(f"missing file: {rel}")
            elif loaded[year].get("tax_year") != year or loaded[year].get("schedule") != schedule:
                errors.append(f"{rel}: tax_year/schedule header does not match its path")
        data = loaded[year]
        if data is None:
            continue
        constants = data.get("constants", {})
        if row["id"] not in constants:
            errors.append(f"{rel}: missing constant '{row['id']}'")
            continue
        value = constants[row["id"]]
        if isinstance(value, float):
            errors.append(f"{rel}: '{row['id']}' is a float, store it as a string")
        elif isinstance(value, (str, int)) and not isinstance(value, bool):
            expected, actual = as_number(row["value"]), as_number(value)
            if expected is not None and expected != actual:
                errors.append(f"{rel}: '{row['id']}' is {value!r} but constants_v1.md says {row['value']!r}")
    documented = {(int(r["year"]), r["id"]) for r in load_constant_rows(md_path) if r["year"].isdigit()}
    for year, data in loaded.items():
        for key in (data or {}).get("constants", {}):
            if (year, key) not in documented:
                errors.append(f"tax_rules/{year}/{schedule}.json: constant '{key}' is not in constants_v1.md")
    return errors


def lint(schedule):
    errors, warnings = [], []
    base = os.path.join(ROOT, "docs", "how_to_fill_forms_docs", schedule)
    for name in ("schema_v1.json", "constants_v1.md"):
        if not os.path.exists(os.path.join(base, name)):
            errors.append(f"missing file: {name}")
    if errors:
        return errors, warnings

    schema = json.load(open(os.path.join(base, "schema_v1.json"), encoding="utf-8"))
    constants = load_constants(os.path.join(base, "constants_v1.md"))

    for key in TOP_KEYS:
        if key not in schema:
            errors.append(f"schema: missing top-level key '{key}'")
    if errors:
        return errors, warnings

    revision = schema["revision"]
    if not isinstance(revision, int) or isinstance(revision, bool) or revision < 1:
        errors.append(f"revision must be an integer >= 1, got {revision!r}")

    years = schema["supported_tax_years"]
    if not years or not all(isinstance(y, int) and not isinstance(y, bool) for y in years):
        errors.append(f"supported_tax_years must be a non-empty list of integers, got {years!r}")

    inputs = schema["inputs"]
    for entry in inputs:
        for key in INPUT_KEYS:
            if key not in entry:
                errors.append(f"input '{entry.get('id')}': missing key '{key}'")
        if not isinstance(entry.get("required"), bool):
            errors.append(f"input '{entry.get('id')}': 'required' must be true/false")
        if entry.get("source_kind") not in ("document", "taxpayer_attested"):
            errors.append(f"input '{entry.get('id')}': bad source_kind {entry.get('source_kind')!r}")
    if [e.get("id") for e in inputs[:3]] != STANDARD_INPUTS:
        errors.append(f"inputs must start with {STANDARD_INPUTS}")

    layers = {"raw_inputs": inputs, "derived_objects": schema["derived_objects"],
              "result_fields": schema["result_fields"], "validations": schema["validations"]}
    ids = {name: [e.get("id") for e in entries] for name, entries in layers.items()}
    all_ids = [i for group in ids.values() for i in group]
    field_ids = ids["raw_inputs"] + ids["derived_objects"] + ids["result_fields"]
    for dup in sorted({i for i in all_ids if all_ids.count(i) > 1}):
        errors.append(f"duplicate id: {dup}")
    for entry in schema["out_of_scope"]:
        for key in ("id", "description", "reason", "routes_to"):
            if not str(entry.get(key) or "").strip():
                errors.append(f"out_of_scope '{entry.get('id')}': missing or empty '{key}'")
        if entry.get("id") in ids["raw_inputs"]:
            errors.append(f"out_of_scope '{entry['id']}' also appears as a raw_input")

    graph, pretrained, external = {}, set(), set()
    for layer, text_key in RULE_LAYERS.items():
        required_keys = ["id", "depends_on", text_key, "provenance"]
        required_keys += ["severity"] if layer == "validations" else ["type"]
        for entry in layers[layer]:
            oid = entry.get("id")
            label = f"{layer} '{oid}'"
            for key in required_keys:
                if key not in entry:
                    errors.append(f"{label}: missing key '{key}'")
            dep = entry.get("depends_on", {})
            if list(dep.keys()) != DEP_KEYS:
                errors.append(f"{label}: depends_on keys must be exactly {DEP_KEYS}")
            for category in ("raw_inputs", "derived_objects", "result_fields"):
                for ref in dep.get(category, []):
                    if ref not in ids[category]:
                        errors.append(f"{label}: depends_on.{category} references unknown id '{ref}'")
            for ref in dep.get("irs_constants", []):
                if ref not in constants:
                    errors.append(f"{label}: constant '{ref}' not found in constants_v1.md")
            for ref in dep.get("external_dependencies", []):
                if not re.fullmatch(r"[a-z0-9_]+\.[a-z0-9_]+", ref):
                    errors.append(f"{label}: external dependency '{ref}' must be 'module.field'")

            provenance = entry.get("provenance")
            if not isinstance(provenance, str):
                errors.append(f"{label}: provenance must be one of the strings {sorted(PROVENANCE)}, "
                              f"got {type(provenance).__name__} {provenance!r}; put the source text in 'citation'")
                provenance = None
            elif provenance not in PROVENANCE:
                errors.append(f"{label}: bad provenance {provenance!r}")
            if provenance == "cited" and not entry.get("citation"):
                errors.append(f"{label}: cited but no citation")
            if provenance == "pretrained_knowledge":
                pretrained.add(oid)

            if layer == "validations":
                if entry.get("severity") not in ("blocking", "warning"):
                    errors.append(f"{label}: severity must be 'blocking' or 'warning'")
                if provenance == "external_dependency":
                    errors.append(f"{label}: a validation cannot be an external_dependency")
            else:
                graph[oid] = dep.get("derived_objects", []) + dep.get("result_fields", [])
                if provenance == "external_dependency":
                    external.add(oid)
                    for key in ("expected_schema", "placeholder_default", "placeholder_rationale"):
                        if key not in entry:
                            errors.append(f"{label}: external_dependency missing '{key}'")
                    if not dep.get("external_dependencies"):
                        errors.append(f"{label}: external_dependency but depends_on.external_dependencies is empty")

            listed = {r for refs in dep.values() for r in refs}
            text = str(entry.get(text_key, ""))
            for other in field_ids:
                if other != oid and other not in listed and re.search(
                        rf"(?<![A-Za-z0-9_]){re.escape(other)}(?![A-Za-z0-9_])", text):
                    errors.append(f"{label}: {text_key} mentions '{other}' but depends_on does not list it")
            if PROSE_LINE_REF.search(text):
                warnings.append(f"{label}: {text_key} says '{PROSE_LINE_REF.search(text).group(0)}' in prose; "
                                f"refer to fields of this schedule by id")

    cycle = find_cycle(graph)
    if cycle:
        errors.append("dependency cycle: " + " -> ".join(cycle))

    # when_missing: every optional input says what an empty value means (input conventions C-8)
    raw_deps = {e.get("id"): set(e.get("depends_on", {}).get("raw_inputs", []))
                for layer in ("derived_objects", "result_fields") for e in layers[layer]}

    def downstream_of(input_id):
        hit = {f for f, raws in raw_deps.items() if input_id in raws}
        changed = True
        while changed:
            changed = False
            for f, deps in graph.items():
                if f not in hit and any(d in hit for d in deps):
                    hit.add(f)
                    changed = True
        return hit

    for entry in inputs:
        iid, wm = entry.get("id"), entry.get("when_missing")
        if entry.get("required") is True:
            continue
        label = f"input '{iid}'"
        if not isinstance(wm, dict):
            errors.append(f"{label}: required is false, so 'when_missing' is required")
            continue
        if not str(wm.get("reason") or "").strip():
            errors.append(f"{label}: when_missing needs a 'reason'")
        extra = set(wm) - {"value", "third_party_form", "confirm_when", "question", "reason"}
        if extra:
            errors.append(f"{label}: when_missing has unknown keys {sorted(extra)}")
        if "value" not in wm:
            errors.append(f"{label}: when_missing needs 'value'")
        if "third_party_form" not in wm:
            errors.append(f"{label}: when_missing needs 'third_party_form' (a form name, or null)")
        form = wm.get("third_party_form")
        conf = wm.get("confirm_when")
        conf_s = str(conf or "").strip()
        if not conf_s:
            errors.append(f"{label}: when_missing needs 'confirm_when' (\"never\", \"always\" or a condition)")
        elif form not in (None, "") and conf_s != "never":
            errors.append(f"{label}: has third_party_form, so confirm_when must be \"never\"")
        elif form in (None, "") and conf_s == "never":
            errors.append(f"{label}: no third_party_form, so confirm_when cannot be \"never\"")
        if conf_s and conf_s != "never" and not str(wm.get("question") or "").strip():
            errors.append(f"{label}: confirm_when is not \"never\", so 'question' is required")
        if conf_s not in ("", "never", "always"):
            below = downstream_of(iid) | {iid}
            for other in field_ids:
                if re.search(rf"(?<![A-Za-z0-9_]){re.escape(other)}(?![A-Za-z0-9_])", conf_s) and other in below:
                    errors.append(f"{label}: confirm_when uses '{other}', which depends on this input")

    # every derived_object / result_field must be exercised by at least one example
    covered = set()
    examples = schema["example_cases"]
    if not isinstance(examples, list) or not examples:
        errors.append("example_cases must be a non-empty list")
        examples = []
    for example in examples:
        label = f"example '{example.get('id')}'"
        for key in ("id", "inputs", "expected"):
            if key not in example:
                errors.append(f"{label}: missing key '{key}'")
        for key in example.get("inputs", {}):
            if key not in ids["raw_inputs"]:
                errors.append(f"{label}: unknown input '{key}'")
        for layer in ("derived_objects", "result_fields"):
            for key, value in example.get("expected", {}).get(layer, {}).items():
                if key not in ids[layer]:
                    errors.append(f"{label}: expected.{layer} has unknown id '{key}'")
                elif is_nontrivial(value):
                    covered.add(key)
    for oid in ids["derived_objects"] + ids["result_fields"]:
        if oid not in covered:
            errors.append(f"'{oid}' is never exercised with a non-zero / true value in any example_cases")

    pretrained |= {cid for cid, prov in constants.items() if prov == "pretrained_knowledge"}
    missing_ids = {m.get("id") for m in schema["missing_source"]}
    if missing_ids != pretrained:
        errors.append(f"missing_source ids {sorted(missing_ids)} != pretrained_knowledge ids {sorted(pretrained)}")

    pending_sources = json.load(open(os.path.join(ROOT, "_pending_sources.json"), encoding="utf-8"))
    registered = {e.get("id") for e in pending_sources.get(schedule, [])}
    if registered != pretrained:
        errors.append(f"_pending_sources.json[{schedule}] ids {sorted(registered)} != {sorted(pretrained)}")

    pending_deps = json.load(open(os.path.join(ROOT, "_pending_dependencies.json"), encoding="utf-8"))
    registered = {e.get("id") for key, entries in pending_deps.items() if not key.startswith("_")
                  for e in entries if e.get("dependent") == schedule}
    if registered != external:
        errors.append(f"_pending_dependencies.json ids for {schedule} {sorted(registered)} != {sorted(external)}")

    return errors, warnings


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--constants"]
    if len(args) != 1:
        sys.exit("usage: python3 lint_schema.py <schedule> [--constants]")
    found_errors, found_warnings = lint(args[0])
    if "--constants" in sys.argv and not found_errors:
        found_errors += lint_constants(args[0])
    for message in found_warnings:
        print("WARN ", message)
    for message in found_errors:
        print("ERROR", message)
    print(f"{len(found_errors)} error(s), {len(found_warnings)} warning(s)")
    sys.exit(1 if found_errors else 0)
