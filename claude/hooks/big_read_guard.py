#!/usr/bin/env python3
"""openbot-lean: PreToolUse guard for Claude Code's Read tool.

A whole read of a big text file stays in the chat, and every later model call re-reads it. This hook denies a Read of a text
file over `limit` bytes when no offset/limit is given, and tells the model how to read it cheaply (grep, then a section).
Images, PDFs and notebooks pass, and so do files under `full_read_dirs` (team briefs, fact tables).
Settings: big_read_guard.json next to this file. Any error lets the read through: the hook never blocks by accident."""
import json, os, sys

def main():
    cfg = {"limit": 24000, "full_read_dirs": []}
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "big_read_guard.json")) as f:
            cfg.update(json.load(f))
    except Exception:
        pass
    d = json.load(sys.stdin)
    ti = d.get("tool_input") or {}
    p = ti.get("file_path") or ""
    if not p or ti.get("offset") or ti.get("limit") or not os.path.isfile(p):
        return
    if p.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".ipynb")):
        return
    real = os.path.realpath(p)
    for d0 in cfg["full_read_dirs"]:
        if real.startswith(os.path.realpath(os.path.expanduser(d0)).rstrip("/") + "/"):
            return
    size = os.path.getsize(p)
    if size <= int(cfg["limit"]):
        return
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
        "permissionDecisionReason": f"{p} is {size // 1024} KB: a whole read stays in context for every later call. "
                                    "Find the part you need first (grep -n for a heading or name), then Read it with offset/limit."}}))

try:
    main()
except Exception:
    pass
