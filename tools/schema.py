"""Read and edit a schedule's schema_v1.json one entry at a time. No LLM involved.

schema_v1.json is the only source of truth for the draft; draft_v1.md is generated from it
(render_draft.py) for people to read. Agents should use this tool instead of reading the whole file.

Read:
  schema.py <schedule> list [--layer L]          one line per entry: id | type / severity | first sentence
  schema.py <schedule> top                       version, revision, years, scope_statement, sources
  schema.py <schedule> show <id> [<id> ...]      full JSON of those entries
                         [--deps]                also the full entries they directly depend on, and the
                                                 ids that depend on them
  schema.py <schedule> find <text>               ids of entries whose content contains the text
  schema.py <schedule> layer <L>                 full JSON of one whole layer

Write (doc-agent only):
  schema.py <schedule> put --layer L --file F    F holds one entry or a list of entries; an entry whose id
                         [--after <id>]          exists in that layer is replaced in place, otherwise appended
                                                 (or inserted after --after)
  schema.py <schedule> delete <id> [<id> ...]
  schema.py <schedule> set <key> --file F        replace a top-level key with the JSON in F
  schema.py <schedule> set <key> --value JSON    same, JSON given inline (e.g. --value 9)
  schema.py <schedule> bump                      revision + 1

Layers: inputs, derived_objects, missing_source, out_of_scope, result_fields, validations, example_cases.
`version` cannot be changed with this tool (only the user changes it).
"""
import argparse
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYERS = ("inputs", "derived_objects", "missing_source", "out_of_scope", "result_fields",
          "validations", "example_cases")
DEP_KEYS = {"raw_inputs": "inputs", "derived_objects": "derived_objects", "result_fields": "result_fields"}


def schema_path(schedule):
    return os.path.join(ROOT, "docs", "how_to_fill_forms_docs", schedule, "schema_v1.json")


def load(schedule):
    with open(schema_path(schedule), encoding="utf-8") as f:
        return json.load(f)


def save(schedule, schema):
    with open(schema_path(schedule), "w", encoding="utf-8") as f:
        json.dump(schema, f, indent=2, ensure_ascii=False)
        f.write("\n")


def first_sentence(text, limit=70):
    text = " ".join(str(text or "").split())
    cut = re.split(r"(?<=[。；])|(?<=[.;])\s", text, maxsplit=1)[0]
    return cut if len(cut) <= limit else cut[:limit] + "…"


def summary_line(layer, e):
    if layer == "inputs":
        wm = e.get("when_missing") or {}
        extra = "required" if e.get("required") else f"optional, confirm_when={wm.get('confirm_when')}"
        return f"{e['id']} | {str(e.get('type'))[:50]} | {extra} | {first_sentence(e.get('description'))}"
    if layer in ("derived_objects", "result_fields"):
        return f"{e['id']} | {str(e.get('type'))[:50]} | {first_sentence(e.get('description'))}"
    if layer == "validations":
        return f"{e['id']} | {e.get('severity')} | {first_sentence(e.get('description') or e.get('condition'))}"
    if layer == "out_of_scope":
        return f"{e['id']} | -> {e.get('routes_to')} | {first_sentence(e.get('description'))}"
    if layer == "missing_source":
        return f"{e['id']} | {e.get('status')} | {first_sentence(e.get('needed_document'))}"
    return f"{e['id']} | {first_sentence(e.get('title'))}"


def index(schema):
    return {e["id"]: (layer, e) for layer in LAYERS for e in schema.get(layer, [])
            if isinstance(e, dict) and layer not in ("missing_source",)}


def dump(obj):
    print(json.dumps(obj, indent=2, ensure_ascii=False))


def cmd_list(schema, args):
    print(f"{schema['schedule']} {schema['version']} revision {schema['revision']}")
    for layer in ([args.layer] if args.layer else LAYERS):
        entries = schema.get(layer, [])
        print(f"\n[{layer}] {len(entries)}")
        for e in entries:
            print("  " + summary_line(layer, e))


def cmd_top(schema, _args):
    dump({k: schema[k] for k in ("schedule", "version", "revision", "supported_tax_years",
                                 "scope_statement", "sources")})


def cmd_show(schema, args):
    idx = index(schema)
    missing = [i for i in args.ids if i not in idx]
    if missing:
        sys.exit(f"unknown id(s): {missing}. Use `list` to see ids.")
    shown = set()

    def emit(i, note=""):
        if i in shown:
            return
        shown.add(i)
        layer, e = idx[i]
        print(f"--- [{layer}] {i}{note}")
        dump(e)

    for i in args.ids:
        emit(i)
    if args.deps:
        for i in args.ids:
            deps = idx[i][1].get("depends_on") or {}
            for key in DEP_KEYS:
                for d in deps.get(key, []):
                    if d in idx:
                        emit(d, f"  (dependency of {i})")
            users = [j for j, (_, e) in idx.items()
                     if any(i in (e.get("depends_on") or {}).get(k, []) for k in DEP_KEYS)]
            print(f"--- used by ({i}): {', '.join(users) if users else 'nothing'}")
            for name, layer in (("constants", "irs_constants"), ("external", "external_dependencies")):
                if deps.get(layer):
                    print(f"--- {name} ({i}): {', '.join(deps[layer])}")
    ms = [m for m in schema.get("missing_source", []) if m.get("id") in args.ids]
    if ms:
        print("--- [missing_source]")
        dump(ms)


def cmd_find(schema, args):
    needle = args.text.lower()
    for layer in LAYERS:
        hits = [e["id"] for e in schema.get(layer, [])
                if needle in json.dumps(e, ensure_ascii=False).lower()]
        if hits:
            print(f"[{layer}] {', '.join(hits)}")


def cmd_layer(schema, args):
    dump(schema.get(args.layer, []))


def read_json_arg(args):
    if args.file:
        with open(args.file, encoding="utf-8") as f:
            return json.load(f)
    return json.loads(args.value)


def cmd_put(schema, args):
    with open(args.file, encoding="utf-8") as f:
        data = json.load(f)
    entries = data if isinstance(data, list) else [data]
    layer = schema.setdefault(args.layer, [])
    for e in entries:
        if not isinstance(e, dict) or not e.get("id"):
            sys.exit("every entry must be an object with an 'id'")
        other = [l for l in LAYERS if l not in (args.layer, "missing_source")
                 and args.layer != "missing_source"
                 and any(x.get("id") == e["id"] for x in schema.get(l, []))]
        if other:
            sys.exit(f"id '{e['id']}' already exists in layer {other[0]}")
        pos = next((n for n, x in enumerate(layer) if x.get("id") == e["id"]), None)
        if pos is not None:
            layer[pos] = e
            print(f"replaced [{args.layer}] {e['id']}")
        elif args.after:
            at = next((n for n, x in enumerate(layer) if x.get("id") == args.after), None)
            if at is None:
                sys.exit(f"--after id '{args.after}' not found in {args.layer}")
            layer.insert(at + 1, e)
            args.after = e["id"]
            print(f"inserted [{args.layer}] {e['id']}")
        else:
            layer.append(e)
            print(f"appended [{args.layer}] {e['id']}")
    return True


def cmd_delete(schema, args):
    for i in args.ids:
        found = False
        for layer in LAYERS:
            before = len(schema.get(layer, []))
            schema[layer] = [e for e in schema.get(layer, []) if e.get("id") != i]
            if len(schema[layer]) != before:
                print(f"deleted [{layer}] {i}")
                found = True
        if not found:
            sys.exit(f"unknown id: {i}")
    return True


def cmd_set(schema, args):
    if args.key == "version":
        sys.exit("version is changed only by the user")
    if args.key in LAYERS:
        sys.exit("use put / delete for layer entries")
    if args.key not in schema:
        sys.exit(f"unknown top-level key: {args.key}")
    schema[args.key] = read_json_arg(args)
    print(f"set {args.key}")
    return True


def cmd_bump(schema, _args):
    schema["revision"] = int(schema["revision"]) + 1
    print(f"revision -> {schema['revision']}")
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("schedule")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list"); p.add_argument("--layer", choices=LAYERS)
    sub.add_parser("top")
    p = sub.add_parser("show"); p.add_argument("ids", nargs="+"); p.add_argument("--deps", action="store_true")
    p = sub.add_parser("find"); p.add_argument("text")
    p = sub.add_parser("layer"); p.add_argument("layer", choices=LAYERS)
    p = sub.add_parser("put"); p.add_argument("--layer", required=True, choices=LAYERS)
    p.add_argument("--file", required=True); p.add_argument("--after")
    p = sub.add_parser("delete"); p.add_argument("ids", nargs="+")
    p = sub.add_parser("set"); p.add_argument("key")
    g = p.add_mutually_exclusive_group(required=True); g.add_argument("--file"); g.add_argument("--value")
    sub.add_parser("bump")
    args = ap.parse_args()

    schema = load(args.schedule)
    changed = {"list": cmd_list, "top": cmd_top, "show": cmd_show, "find": cmd_find, "layer": cmd_layer,
               "put": cmd_put, "delete": cmd_delete, "set": cmd_set, "bump": cmd_bump}[args.cmd](schema, args)
    if changed:
        save(args.schedule, schema)


if __name__ == "__main__":
    main()
