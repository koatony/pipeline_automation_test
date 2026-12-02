"""Generate draft_v1.md from schema_v1.json (and constants_v1.md). No LLM involved.

schema_v1.json is the source of truth. draft_v1.md is a readable copy for people; agents do not read it
and nobody edits it by hand: it is overwritten every time this runs.

Usage: python3 render_draft.py <schedule>
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def code(value):
    return f"`{json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value}`"


def deps_line(d):
    d = d or {}
    parts = []
    for key in ("raw_inputs", "derived_objects", "result_fields", "irs_constants", "external_dependencies"):
        items = d.get(key) or []
        parts.append(f"{key}: " + (", ".join(f"`{i}`" for i in items) if items else "—"))
    return "；".join(parts)


def block(text):
    return "\n".join("  " + line for line in str(text).split("\n"))


def render_entry(e, body_keys):
    out = [f"### `{e['id']}`"]
    for key, value in e.items():
        if key == "id":
            continue
        if key == "depends_on":
            out.append(f"- depends_on: {deps_line(value)}")
        elif key in body_keys:
            out.append(f"- {key}:\n\n{block(value)}\n")
        elif key == "when_missing" and isinstance(value, dict):
            out.append("- when_missing: " + "；".join(
                f"{k} {code(v)}" if k in ("value", "third_party_form", "confirm_when") else f"{k}：{v}"
                for k, v in value.items()))
        elif isinstance(value, (dict, list)):
            out.append(f"- {key}: `{json.dumps(value, ensure_ascii=False)}`")
        elif key in ("type", "required", "source_kind", "severity", "provenance"):
            out.append(f"- {key}: {code(value)}")
        else:
            out.append(f"- {key}: {value}")
    return "\n".join(out) + "\n"


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    schedule = sys.argv[1]
    base = os.path.join(ROOT, "docs", "how_to_fill_forms_docs", schedule)
    with open(os.path.join(base, "schema_v1.json"), encoding="utf-8") as f:
        s = json.load(f)

    md = [f"# {schedule} 規則草稿",
          "",
          "> 這份檔案由 `tools/render_draft.py` 從 `schema_v1.json` 自動產生，只給人閱讀。"
          "不要手動修改；要改規則請改 `schema_v1.json`。",
          "",
          f"- schedule: `{s['schedule']}`", f"- version: `{s['version']}`", f"- revision: `{s['revision']}`",
          f"- supported_tax_years: `{s['supported_tax_years']}`", "",
          "## 0. 範圍聲明", "", s["scope_statement"], "", "來源文件："]
    md += [f"- `{name}`" for name in s.get("sources", [])]

    md += ["", "## 1. raw_inputs", ""]
    md += [render_entry(e, ()) for e in s["inputs"]]
    md += ["## 2. derived_objects", ""]
    md += [render_entry(e, ("rule",)) for e in s["derived_objects"]]
    md += ["## 3. missing_source", "", "| id | drafted_basis | needed_document | status |", "|---|---|---|---|"]
    md += [f"| `{m['id']}` | {m.get('drafted_basis', '')} | {m.get('needed_document', '')} | `{m.get('status')}` |"
           for m in s.get("missing_source", [])]
    md += ["", "## 4. out_of_scope", ""]
    md += [render_entry(e, ()) for e in s.get("out_of_scope", [])]
    md += ["## 5. result_fields", ""]
    md += [render_entry(e, ("formula",)) for e in s["result_fields"]]
    md += ["## 6. validations", ""]
    md += [render_entry(e, ("condition",)) for e in s["validations"]]
    md += ["## 7. example_cases", ""]
    for ex in s.get("example_cases", []):
        body = {k: v for k, v in ex.items() if k not in ("id", "title")}
        md += [f"### `{ex['id']}`：{ex.get('title', '')}", "", "```json",
               json.dumps(body, indent=2, ensure_ascii=False), "```", ""]

    constants = os.path.join(base, "constants_v1.md")
    if os.path.exists(constants):
        with open(constants, encoding="utf-8") as f:
            table = [line.rstrip("\n") for line in f if line.lstrip().startswith("|")]
        md += ["## 8. constants", "", "完整常數表在 `constants_v1.md`。", ""] + table + [""]

    out = os.path.join(base, "draft_v1.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(md).rstrip("\n") + "\n")
    print(f"wrote {os.path.relpath(out, ROOT)} ({os.path.getsize(out):,} bytes) from schema revision {s['revision']}")


if __name__ == "__main__":
    main()
