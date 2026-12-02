"""Print, in one go, the background an agent needs at the start of a round. No LLM involved.

Replaces several separate look-ups (state, user decisions, change log, ambiguities, last report, handoff)
with one command, so the agent spends one step instead of five.

Usage (from anywhere):
  python3 brief.py <schedule> --for verify   state, user decisions, changes since the last verify report,
                                             coder ambiguities, last report's findings (one line each),
                                             agents' replies written since the last report
  python3 brief.py <schedule> --for doc      state, user decisions, the doc-agent handoff, earlier changes to
                                             the ids named in the handoff
  python3 brief.py <schedule> --for coder    state, the coder handoff, draft changes since the code was last
                                             changed, current ambiguities
  python3 brief.py <schedule> --for test     the test-agent handoff and the test-agent's own recent changes
                                             (nothing from the draft, the code or other agents)
"""
import argparse
import datetime
import glob
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from core.changelog_repo import read_changelog as changelog


def load(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def short(text, limit):
    text = " ".join(str(text or "").split())
    return text if len(text) <= limit else text[:limit] + "…"


def section(title):
    print(f"\n## {title}")



def print_changes(entries, limit=220):
    if not entries:
        print("(none)")
    for e in entries:
        tail = f" finding={e['finding']}" if e.get("finding") else ""
        print(f"#{e['seq']} r{e['round']} {e['actor']} ids={','.join(e['ids']) or '-'}{tail}\n"
              f"    change: {short(e['change'], limit)}\n    reason: {short(e['reason'], limit)}")


def last_report(schedule):
    paths = glob.glob(os.path.join(ROOT, "verify_reports", schedule, "round_*.json"))
    if not paths:
        return None, None
    path = max(paths, key=lambda p: int(re.search(r"round_(\d+)\.json$", p).group(1)))
    return path, load(path)


def mtime_iso(path):
    return datetime.datetime.fromtimestamp(os.path.getmtime(path)).astimezone().isoformat(timespec="seconds")


def print_state(schedule):
    state = load(os.path.join(ROOT, "state", f"{schedule}.json"), {})
    schema = load(os.path.join(ROOT, "docs", "how_to_fill_forms_docs", schedule, "schema_v1.json"), {})
    amb = load(os.path.join(ROOT, "feedback", schedule, "ambiguities.json"), {})
    section("state")
    print(f"round {state.get('round')} / {state.get('stage')} / {state.get('status')} (max_rounds {state.get('max_rounds')})")
    print(f"schema {schema.get('version')} revision {schema.get('revision')}; "
          f"code was written against {amb.get('draft_version')} revision {amb.get('draft_revision')}")


def print_decisions(schedule):
    section("user decisions (must be followed)")
    path = os.path.join(ROOT, "decisions", f"{schedule}.md")
    print(open(path, encoding="utf-8").read().strip() if os.path.exists(path) else "(none)")


def print_handoff(schedule, role):
    section(f"handoff for {role}-agent")
    data = load(os.path.join(ROOT, "verify_reports", schedule, f"handoff_{role}_agent.json"))
    print("(no handoff file)" if data is None else json.dumps(data, indent=1, ensure_ascii=False))
    return data


def print_ambiguities(schedule):
    section("coder ambiguities (feedback/<schedule>/ambiguities.json)")
    amb = load(os.path.join(ROOT, "feedback", schedule, "ambiguities.json"), {})
    items = amb.get("ambiguities", [])
    if not items:
        print("(none)")
    for a in items:
        print(f"{a.get('id')} [{a.get('category')}/{a.get('kind')}] affects_result={a.get('affects_result')} "
              f"rules={','.join(a.get('rule_ids', []))}\n    Q: {short(a.get('question'), 300)}\n"
              f"    taken: {short(a.get('interpretation_taken'), 300)}")


def for_verify(schedule):
    """彙整 verify-agent 審查所需背景：當前狀態、前輪報告與待修項目、最新變更、程式歧義及各 agent 回覆。"""
    print_state(schedule)
    print_decisions(schedule)
    path, report = last_report(schedule)
    since = mtime_iso(path) if path else ""
    section(f"last report: {os.path.basename(path) if path else '(none, this is the first round)'}")
    if report:
        print(f"status {report.get('status')}, next_fix_layer {report.get('next_fix_layer')}, "
              f"draft revision {report.get('draft_revision')}")
        for f in report.get("findings", []):
            print(f"{f.get('id')} {f.get('verdict')} blocking={f.get('blocking')} -> {f.get('assigned_to')} "
                  f"rules={','.join(f.get('rule_ids', []))} | {short(f.get('evidence'), 160)}")
        for n in report.get("notes", []):
            print(f"note: {short(n, 200)}")
        nums = [int(f["id"].split("-")[1]) for f in report.get("findings", []) if "-" in str(f.get("id"))]
        earlier = [int(m) for p in glob.glob(os.path.join(ROOT, "verify_reports", schedule, "**", "round_*.json"),
                                             recursive=True)
                   for m in re.findall(r'"id":\s*"F-(\d+)"', open(p, encoding="utf-8").read())]
        print(f"next finding id: F-{max(nums + earlier + [0]) + 1:03d}")
    section(f"changes since the last report ({since or 'all'})")
    print_changes([e for e in changelog(schedule) if e["time"] > since])
    print_ambiguities(schedule)
    section("agents' replies written since the last report")
    shown = False
    for rel in (f"feedback/{schedule}/doc_agent_response.json", f"test_cases/{schedule}/test_agent_response.json"):
        p = os.path.join(ROOT, rel)
        if os.path.exists(p) and (not path or os.path.getmtime(p) > os.path.getmtime(path)):
            print(f"{rel}:\n{json.dumps(load(p), indent=1, ensure_ascii=False)}")
            shown = True
    if not shown:
        print("(none)")


def for_doc(schedule):
    print_state(schedule)
    print_decisions(schedule)
    handoff = print_handoff(schedule, "doc")
    ids = set(re.findall(r'"(?:id|rule_ids?)":\s*(?:"([^"]+)"|\[([^\]]*)\])', json.dumps(handoff or {})))
    wanted = {x for pair in ids for part in pair for x in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", part)}
    section("earlier changes to the ids named in the handoff")
    print_changes([e for e in changelog(schedule) if wanted & set(e["ids"])][-15:])


def for_coder(schedule):
    print_state(schedule)
    print_handoff(schedule, "coder")
    log = changelog(schedule)
    last_code = max([e["seq"] for e in log if e["actor"] == "coder-agent"] or [0])
    section(f"draft changes since the code was last changed (after #{last_code})")
    print_changes([e for e in log if e["seq"] > last_code and e["actor"] in ("doc-agent", "user", "orchestrator")])
    print_ambiguities(schedule)


def for_test(schedule):
    print_handoff(schedule, "test")
    section("test-agent's own recent changes")
    print_changes([e for e in changelog(schedule) if e["actor"] == "test-agent"][-10:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("schedule")
    ap.add_argument("--for", dest="role", required=True, choices=("verify", "doc", "coder", "test"))
    args = ap.parse_args()
    print(f"# brief for {args.role}-agent: {args.schedule}")
    {"verify": for_verify, "doc": for_doc, "coder": for_coder, "test": for_test}[args.role](args.schedule)


if __name__ == "__main__":
    main()
