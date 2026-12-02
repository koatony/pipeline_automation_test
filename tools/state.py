"""Pipeline state for one schedule, kept in state/<schedule>.json. Written by the orchestrator only.

  python3 state.py init <schedule> [--max-rounds 3]
  python3 state.py set <schedule> --stage verify --status needs_fix [--round 2] [--note "..."]
  python3 state.py show <schedule>
"""
import argparse
import datetime
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STAGES = ["doc", "coder", "test", "run", "verify", "fix_draft", "fix_tests", "fix_code", "done"]
STATUSES = ["in_progress", "needs_fix", "needs_user", "passed", "round_limit_reached"]


def state_path(schedule):
    return os.path.join(ROOT, "state", f"{schedule}.json")


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init")
    init.add_argument("schedule")
    init.add_argument("--max-rounds", type=int, default=3)
    setter = sub.add_parser("set")
    setter.add_argument("schedule")
    setter.add_argument("--stage", required=True, choices=STAGES)
    setter.add_argument("--status", required=True, choices=STATUSES)
    setter.add_argument("--round", type=int)
    setter.add_argument("--note", default="")
    extend = sub.add_parser("extend", help="raise max_rounds; only on the user's explicit approval")
    extend.add_argument("schedule")
    extend.add_argument("--by", type=int, default=1)
    extend.add_argument("--note", required=True)
    show = sub.add_parser("show")
    show.add_argument("schedule")
    args = parser.parse_args()
    path = state_path(args.schedule)

    if args.command == "init":
        if os.path.exists(path):
            sys.exit(f"state already exists: {path}")
        state = {"schedule": args.schedule, "round": 1, "max_rounds": args.max_rounds,
                 "stage": "doc", "status": "in_progress", "updated_at": now(), "history": []}
    else:
        if not os.path.exists(path):
            sys.exit(f"no state for {args.schedule}; run init first")
        state = json.load(open(path, encoding="utf-8"))
        if args.command == "show":
            print(json.dumps(state, indent=2, ensure_ascii=False))
            return
        if args.command == "extend":
            state["max_rounds"] += args.by
            state["updated_at"] = now()
            state["history"].append({"time": state["updated_at"], "round": state["round"], "stage": state["stage"],
                                     "status": state["status"], "note": f"max_rounds -> {state['max_rounds']}: {args.note}"})
        elif args.round is not None:
            if args.round > state["max_rounds"]:
                sys.exit(f"round {args.round} exceeds max_rounds {state['max_rounds']}; "
                         f"set status round_limit_reached and hand over to the user")
            state["round"] = args.round
        if args.command == "set":
            state.update(stage=args.stage, status=args.status, updated_at=now())
            state["history"].append({"time": state["updated_at"], "round": state["round"],
                                     "stage": args.stage, "status": args.status, "note": args.note})

    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(state, open(path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(f"{args.schedule}: round {state['round']} / {state['stage']} / {state['status']}")


if __name__ == "__main__":
    main()
