"""Run one pipeline agent (doc / coder / test / verify) on Gemini with logged tool calls.

Usage (from TaxRAG root):
  python3 pipeline_automation_test/orchestrator/run_agent.py --run-dir <dir> --schedule schedule_b \
      --role doc --round 1 --task "<instruction for this session>" [--model gemini-3.1-flash-lite] [--max-calls 150]

Every LLM call is appended to <run-dir>/calls.jsonl, every tool execution to <run-dir>/tools.jsonl,
and the full conversation of the session is saved to <run-dir>/sessions/<seq>_<role>.json.
File access is restricted per role (pipeline.md "誰可以看什麼"); denied attempts are logged too.
"""
import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]          # TaxRAG root (commands run here)
P = "pipeline_automation_test"
TZ = timezone(timedelta(hours=8))
MAX_TOOL_OUTPUT = 30000
LOOP_WARN, LOOP_STOP = 3, 5   # same tool + same args + same result

SPEC = {"doc": "doc_agent.md", "coder": "coder_agent.md", "test": "test_agent.md", "verify": "verify_agent.md"}
ACTOR = {"doc": "doc-agent", "coder": "coder-agent", "test": "test-agent", "verify": "verify-agent"}
CODE_DIRS = ["models", "validators", "calculators", "parsers", "processors"]
FORBIDDEN_ALL = [f"{P}/_archive", f"{P}/_runs", f"{P}/orchestrator"]


def policy(role, s):
    """Return (read_prefixes, write_prefixes, python_free) for a role. Paths relative to ROOT."""
    common = [f"{P}/prompts/{SPEC[role]}", f"{P}/prompts/input_conventions.md"]
    if role == "doc":
        read = common + [f"{P}/sources/{s}", f"{P}/decisions/{s}.md", f"{P}/changelog/{s}.jsonl",
                         f"{P}/docs/how_to_fill_forms_docs/{s}", f"{P}/verify_reports/{s}/handoff_doc_agent.json",
                         f"{P}/_pending_sources.json", f"{P}/_pending_dependencies.json",
                         f"{P}/feedback/{s}/doc_agent_response.json"]
        write = [f"{P}/docs/how_to_fill_forms_docs/{s}", f"{P}/_pending_sources.json",
                 f"{P}/_pending_dependencies.json", f"{P}/feedback/{s}/doc_agent_response.json"]
        return read, write, False
    if role == "coder":
        read = common + [f"{P}/docs/how_to_fill_forms_docs/{s}/schema_v1.json",
                         f"{P}/docs/how_to_fill_forms_docs/{s}/constants_v1.md",
                         f"{P}/tax_rules", f"{P}/feedback/{s}", f"{P}/changelog/{s}.jsonl",
                         f"{P}/verify_reports/{s}/handoff_coder_agent.json", f"{P}/__init__.py",
                         "processors/validators/schedule_e.py", "processors/base_parser.py",
                         "processors/parsers/schedule_e.py"] + [f"{P}/{d}" for d in CODE_DIRS]
        write = [f"{P}/{d}/{s}.py" for d in CODE_DIRS] + [f"{P}/tax_rules", f"{P}/feedback/{s}"]
        return read, write, True
    if role == "test":
        read = common + [f"{P}/sources/{s}", f"{P}/test_cases/{s}", f"{P}/changelog/{s}.jsonl",
                         f"{P}/verify_reports/{s}/handoff_test_agent.json"]
        write = [f"{P}/test_cases/{s}"]
        return read, write, False
    if role == "verify":
        read = [P]
        write = [f"{P}/verify_reports/{s}"]
        return read, write, True
    raise ValueError(role)


def rel(path_str):
    """Normalize a path (relative to ROOT or absolute) to a ROOT-relative posix string, or None if outside."""
    p = Path(path_str)
    if not p.is_absolute():
        p = ROOT / p
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return None


def under(r, prefixes):
    return any(r == x or r.startswith(x.rstrip("/") + "/") for x in prefixes)


def can_read(r, read):
    if r is None or under(r, FORBIDDEN_ALL):
        return False
    return under(r, read)


def can_read_dir(r, read):
    """A directory may be recursed only if it is inside an allowed prefix and contains no forbidden folder."""
    if not can_read(r, read):
        return False
    return not any(f.startswith(r.rstrip("/") + "/") for f in FORBIDDEN_ALL)


def can_write(r, write):
    return r is not None and not under(r, FORBIDDEN_ALL) and under(r, write)


READ_CMDS = {"grep", "ls", "head", "tail", "sed", "wc", "cat", "find", "diff", "sort", "uniq", "echo", "cut", "jq", "awk", "tr", "nl", "true"}
DENY_CMDS = {"rm", "mv", "cp", "git", "curl", "wget", "pip", "pip3", "chmod", "chown", "sudo", "ln", "tee", "dd", "bash", "sh", "env", "xargs", "nohup", "kill", "touch", "mkdir"}


def check_command(cmd, role, read, write, python_free):
    """Best-effort static check. Returns None if allowed, else a reason string."""
    head = cmd.split("<<", 1)[0]  # heredoc body is stdin data, not paths
    try:
        lex = shlex.shlex(head, posix=True, punctuation_chars=";&|<>()")
        lex.whitespace_split = True
        tokens = list(lex)
    except ValueError as e:
        return f"cannot parse command: {e}"
    expect_cmd = True
    prev = None
    skip = set()   # indexes of python -c code strings (code is logged, not path-checked)
    for i, t in enumerate(tokens):
        if i in skip:
            continue
        if t in {";", "&&", "||", "|", "&", "(", ")"}:
            expect_cmd = True
            prev = t
            continue
        if t in {">", ">>"}:
            prev = t
            continue
        if expect_cmd:
            expect_cmd = False
            base = os.path.basename(t)
            if base in DENY_CMDS:
                return f"command '{base}' is not allowed"
            if base in ("python3", "python"):
                nxt = tokens[i + 1] if i + 1 < len(tokens) else ""
                if nxt.startswith(f"{P}/tools/") or nxt.startswith("tools/"):
                    pass
                elif nxt in ("-c", "-", "-m") and python_free:
                    if nxt == "-c":
                        skip.update({i + 1, i + 2})
                else:
                    return (f"python3 may only run {P}/tools/*.py" +
                            (" or -c/-/-m snippets" if python_free else "") + f" for {role}-agent")
            elif base not in READ_CMDS and base != "cd":
                return f"command '{base}' is not allowed"
            if base == "cd":
                return "cd is not allowed; commands always run from the TaxRAG root"
            prev = t
            continue
        # argument token
        if prev in {">", ">>"}:
            r = rel(t)
            if not can_write(r, write):
                return f"no write permission for '{t}'"
            prev = t
            continue
        prev = t
        if t.startswith("-") or ("/" not in t and t not in {".", ".."} and not (ROOT / t).exists()):
            continue
        r = rel(t)
        if r is None:
            return f"path '{t}' is outside the TaxRAG root"
        if r.startswith(f"{P}/tools/") and r.endswith(".py"):
            continue
        full = ROOT / r
        if "/" not in t and not full.exists():
            continue
        if full.is_dir():
            if not can_read_dir(r, read):
                return f"no read permission for directory '{t}' (name a permitted subfolder or file)"
        elif not can_read(r, read) and not can_write(r, write):
            return f"no read permission for '{t}'"
    return None


TOOLS = [{"functionDeclarations": [
    {"name": "run_command",
     "description": "Run a shell command from the TaxRAG root (the parent of pipeline_automation_test/). "
                    "Allowed: python3 pipeline_automation_test/tools/*.py, read-only utilities (grep, ls, head, tail, sed -n, wc, cat, find, diff), "
                    "heredoc stdin, and for some roles python3 -c / python3 - snippets. Output is truncated to 30000 characters.",
     "parameters": {"type": "object", "properties": {"command": {"type": "string"}}, "required": ["command"]}},
    {"name": "read_file",
     "description": "Read a text file (path relative to the TaxRAG root). Returns lines with line numbers. Use offset/limit for big files.",
     "parameters": {"type": "object", "properties": {"path": {"type": "string"},
                                                     "offset": {"type": "integer", "description": "1-based first line"},
                                                     "limit": {"type": "integer", "description": "max lines, default 2000"}},
                    "required": ["path"]}},
    {"name": "write_file",
     "description": "Create or overwrite a text file (path relative to the TaxRAG root). Parent folders are created.",
     "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}},
                    "required": ["path", "content"]}},
    {"name": "edit_file",
     "description": "Replace one exact occurrence of old_text with new_text in a file. old_text must occur exactly once.",
     "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "old_text": {"type": "string"},
                                                     "new_text": {"type": "string"}},
                    "required": ["path", "old_text", "new_text"]}},
    {"name": "list_dir",
     "description": "List a directory (path relative to the TaxRAG root).",
     "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}},
]}]


def truncate(s):
    if len(s) <= MAX_TOOL_OUTPUT:
        return s
    return s[:MAX_TOOL_OUTPUT] + f"\n...[truncated, {len(s) - MAX_TOOL_OUTPUT} more characters]"


def exec_tool(name, args, role, read, write, python_free):
    """Returns (result_text, denied_reason_or_None)."""
    try:
        if name == "run_command":
            cmd = args.get("command", "")
            why = check_command(cmd, role, read, write, python_free)
            if why:
                return f"DENIED: {why}", why
            env = dict(os.environ)
            env.pop("GEMINI_API_KEY", None)
            proc = subprocess.run(cmd, shell=True, cwd=ROOT, capture_output=True, text=True, timeout=600,
                                  executable="/bin/bash", env=env)
            out = proc.stdout + (("\n[stderr]\n" + proc.stderr) if proc.stderr else "")
            return truncate(f"[exit {proc.returncode}]\n{out}"), None
        path = args.get("path", "")
        r = rel(path)
        if name == "read_file":
            if not can_read(r, read) and not can_write(r, write):
                return f"DENIED: no read permission for '{path}'", "read denied"
            lines = (ROOT / r).read_text(encoding="utf-8", errors="replace").splitlines()
            off = max(int(args.get("offset") or 1), 1)
            lim = int(args.get("limit") or 2000)
            chunk = lines[off - 1: off - 1 + lim]
            body = "\n".join(f"{off + i}\t{l}" for i, l in enumerate(chunk))
            more = f"\n[file has {len(lines)} lines; showed {off}-{off + len(chunk) - 1}]" if len(lines) > len(chunk) else ""
            return truncate(body + more), None
        if name == "list_dir":
            if not can_read(r, read) and not (r and any(x.startswith(r.rstrip('/') + '/') for x in read)):
                return f"DENIED: no read permission for '{path}'", "list denied"
            d = ROOT / r
            entries = []
            for e in sorted(d.iterdir()):
                er = rel(str(e))
                if under(er, FORBIDDEN_ALL) or e.name == "__pycache__":
                    continue
                if can_read(er, read) or can_write(er, write) or any(x.startswith(er + "/") for x in read):
                    entries.append(e.name + ("/" if e.is_dir() else ""))
            return "\n".join(entries) or "(empty or no visible entries)", None
        if name == "write_file":
            if not can_write(r, write):
                return f"DENIED: no write permission for '{path}'", "write denied"
            f = ROOT / r
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(args.get("content", ""), encoding="utf-8")
            return f"wrote {len(args.get('content', ''))} characters to {r}", None
        if name == "edit_file":
            if not can_write(r, write):
                return f"DENIED: no write permission for '{path}'", "write denied"
            f = ROOT / r
            text = f.read_text(encoding="utf-8")
            n = text.count(args.get("old_text", ""))
            if n != 1:
                return f"ERROR: old_text occurs {n} times (must be exactly 1)", None
            f.write_text(text.replace(args["old_text"], args.get("new_text", ""), 1), encoding="utf-8")
            return f"edited {r}", None
        return f"ERROR: unknown tool {name}", None
    except subprocess.TimeoutExpired:
        return "ERROR: command timed out after 600s", None
    except Exception as e:  # noqa: BLE001
        return f"ERROR: {type(e).__name__}: {e}", None


def now():
    return datetime.now(TZ).isoformat(timespec="seconds")


def append_jsonl(path, obj):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")


def next_seq(path):
    if not path.exists():
        return 1
    with open(path, encoding="utf-8") as f:
        return sum(1 for _ in f) + 1


def call_gemini(model, key, body, log_retry):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    delay = 5
    for attempt in range(1, 9):
        try:
            resp = httpx.post(url, params={"key": key}, json=body, timeout=600)
        except httpx.HTTPError as e:
            log_retry(attempt, f"network: {e}")
            time.sleep(delay); delay = min(delay * 2, 120)
            continue
        if resp.status_code in (429, 500, 502, 503, 504):
            log_retry(attempt, f"HTTP {resp.status_code}: {resp.text[:300]}")
            time.sleep(delay); delay = min(delay * 2, 120)
            continue
        if resp.status_code != 200:
            raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:2000]}")
        return resp.json(), attempt
    raise RuntimeError("Gemini call failed after 8 attempts")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--schedule", required=True)
    ap.add_argument("--role", required=True, choices=list(SPEC))
    ap.add_argument("--round", type=int, required=True)
    ap.add_argument("--stage", required=True, help="label for logs, e.g. doc, coder_A, fix_draft")
    ap.add_argument("--task", required=True)
    ap.add_argument("--model", default="gemini-3.1-flash-lite")
    ap.add_argument("--max-calls", type=int, default=150)
    a = ap.parse_args()

    from dotenv import load_dotenv
    load_dotenv(ROOT.parent / ".env")
    key = os.environ["GEMINI_API_KEY"]

    run_dir = Path(a.run_dir)
    (run_dir / "sessions").mkdir(parents=True, exist_ok=True)
    calls_log, tools_log, sess_log = run_dir / "calls.jsonl", run_dir / "tools.jsonl", run_dir / "sessions.jsonl"
    session_seq = next_seq(sess_log)
    session_id = f"S{session_seq:03d}_{a.stage}"

    read, write, python_free = policy(a.role, a.schedule)
    spec = (ROOT / P / "prompts" / SPEC[a.role]).read_text(encoding="utf-8")
    harness = (
        "\n\n## 執行環境（由 orchestrator 提供）\n"
        f"- 你透過工具工作：run_command、read_file、write_file、edit_file、list_dir。所有路徑都相對於 TaxRAG 根目錄，"
        f"也就是 `{P}/` 的上一層；指令一律在 TaxRAG 根目錄執行，不能 cd。\n"
        "- 讀寫權限依你的角色規格強制執行；被拒絕的操作會回傳 DENIED，請改用允許的方式，不要重試同一個被拒的操作。\n"
        "- 寫檔用 write_file / edit_file。shell 的寫入（重新導向、rm、mv、mkdir 等）不允許。\n"
        f"- 表格：`{a.schedule}`；目前輪數：{a.round}。\n"
        "- 完成全部工作、關卡檢查通過後，用一段簡短文字回報結果（不要再呼叫工具），這就代表你這次的工作結束。"
    )
    system = spec + harness
    contents = [{"role": "user", "parts": [{"text": a.task}]}]
    totals = {"calls": 0, "prompt_tokens": 0, "output_tokens": 0, "thought_tokens": 0, "total_tokens": 0,
              "tool_calls": 0, "denied": 0, "retries": 0}
    started = time.time()
    final_text, end_reason = None, "max_calls"
    seen = Counter()
    totals["loop_warnings"] = 0

    for step in range(1, a.max_calls + 1):
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents, "tools": TOOLS}

        def log_retry(attempt, msg):
            totals["retries"] += 1
            append_jsonl(calls_log, {"kind": "retry", "session": session_id, "step": step, "attempt": attempt,
                                     "time": now(), "error": msg})
        t0 = time.time()
        data, attempts = call_gemini(a.model, key, body, log_retry)
        latency = int((time.time() - t0) * 1000)
        usage = data.get("usageMetadata", {})
        cand = (data.get("candidates") or [{}])[0]
        content = cand.get("content") or {"role": "model", "parts": []}
        content.setdefault("role", "model")
        parts = content.get("parts") or []
        totals["calls"] += 1
        totals["prompt_tokens"] += usage.get("promptTokenCount", 0)
        totals["output_tokens"] += usage.get("candidatesTokenCount", 0)
        totals["thought_tokens"] += usage.get("thoughtsTokenCount", 0)
        totals["total_tokens"] += usage.get("totalTokenCount", 0)
        fcalls = [p["functionCall"] for p in parts if "functionCall" in p]
        texts = [p["text"] for p in parts if "text" in p and not p.get("thought")]
        append_jsonl(calls_log, {
            "kind": "call", "session": session_id, "role": a.role, "stage": a.stage, "round": a.round,
            "step": step, "time": now(), "latency_ms": latency, "attempts": attempts, "model": a.model,
            "usage": usage, "finish_reason": cand.get("finishReason"),
            "input_added": contents[-1]["parts"] if step > 1 else [{"text": a.task}],
            "response_text": "\n".join(texts), "function_calls": fcalls,
        })
        contents.append(content)
        if not fcalls:
            final_text = "\n".join(texts)
            end_reason = "finished" if cand.get("finishReason") in (None, "STOP") else f"finish:{cand.get('finishReason')}"
            break
        resp_parts = []
        for fc in fcalls:
            name, args = fc.get("name"), fc.get("args") or {}
            t1 = time.time()
            result, denied = exec_tool(name, args, a.role, read, write, python_free)
            totals["tool_calls"] += 1
            if denied:
                totals["denied"] += 1
            sig = (name, json.dumps(args, sort_keys=True, ensure_ascii=False), result)
            seen[sig] += 1
            loop_note = None
            if seen[sig] >= LOOP_STOP:
                loop_note = "stop"
            elif seen[sig] >= LOOP_WARN:
                totals["loop_warnings"] += 1
                loop_note = "warn"
                result = (f"[orchestrator] 你已經用同樣的參數呼叫 {name} {seen[sig]} 次，結果完全相同。"
                          f"重複不會得到新資訊；請改做下一步（修改檔案或結束）。第 {LOOP_STOP} 次會直接結束這個 session。\n\n" + result)
            append_jsonl(tools_log, {"session": session_id, "role": a.role, "stage": a.stage, "round": a.round,
                                     "step": step, "time": now(), "tool": name, "args": args,
                                     "denied": denied, "duration_ms": int((time.time() - t1) * 1000),
                                     "repeat": seen[sig], "loop": loop_note, "result": result})
            fr = {"name": name, "response": {"result": result}}
            if fc.get("id"):
                fr["id"] = fc["id"]
            resp_parts.append({"functionResponse": fr})
        contents.append({"role": "user", "parts": resp_parts})
        if any(v >= LOOP_STOP for v in seen.values()):
            end_reason = "loop_detected"
            break

    summary = {"session": session_id, "role": a.role, "stage": a.stage, "round": a.round, "model": a.model,
               "started": datetime.fromtimestamp(started, TZ).isoformat(timespec="seconds"), "ended": now(),
               "duration_s": int(time.time() - started), "end_reason": end_reason, **totals,
               "task": a.task, "final_text": final_text}
    append_jsonl(sess_log, summary)
    with open(run_dir / "sessions" / f"{session_id}.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "system": system, "contents": contents}, f, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in summary.items() if k != "task"}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
