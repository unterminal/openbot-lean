#!/usr/bin/env python3
"""openbot-lean installer: makes OpenBot agents re-read less context, for Claude and Codex (GPT) agents alike.

    python3 install.py            install or update (safe to run again, e.g. after an OpenBot update or a new agent)
    python3 install.py --check    report what is installed and whether OpenBot still works the way this mod expects
    python3 install.py --dry-run  show what install would change, change nothing
    python3 install.py --uninstall

Paths (override with environment variables):
    OPENBOT_AGENTS_DIR  agent folders           default ~/OpenBot/Agents
    OPENBOT_SHARED      read-in-full folder     default ~/OpenBot/Shared  (team briefs, fact tables)
    OPENBOT_CONFIG_DIR  OpenBot app data        default ~/.config/OpenBot
    CODEX_HOME          Codex home              default ~/.codex

Only Python's standard library. Every file it changes is backed up first or listed in a manifest, so --uninstall removes exactly
what it added and leaves everything else (OpenBot's own files, your settings) alone."""
import argparse, glob, json, os, re, shutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser("~")
AGENTS = os.path.expanduser(os.environ.get("OPENBOT_AGENTS_DIR", "~/OpenBot/Agents"))
SHARED = os.path.expanduser(os.environ.get("OPENBOT_SHARED", "~/OpenBot/Shared"))
OBCONF = os.path.expanduser(os.environ.get("OPENBOT_CONFIG_DIR", "~/.config/OpenBot"))
CODEX = os.path.expanduser(os.environ.get("CODEX_HOME", "~/.codex"))
MANIFEST = ".openbot-lean.json"           # in <agent>/.claude/: what we installed there
FILES = ["agents/frame-checker.md", "hooks/big_read_guard.py"]
HOOK_CMD = 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/big_read_guard.py"'
BEGIN, END = "# >>> openbot-lean >>>", "# <<< openbot-lean <<<"

ok = lambda m: print(f"  ok    {m}")
warn = lambda m: print(f"  WARN  {m}")
act = lambda m, dry: print(f"  {'would' if dry else 'did  '} {m}")


def ours():
    with open(os.path.join(HERE, "claude", "settings.json")) as f:
        return json.load(f)


def agent_dirs():
    return sorted(d for d in glob.glob(os.path.join(AGENTS, "agent-*")) if os.path.isdir(d))


# ---------- Claude agents: <agent>/.claude/ (OpenBot starts Claude Code there with project settings on) ----------
def claude_install(a, dry):
    c = os.path.join(a, ".claude")
    man = {"files": [], "settings_created": False, "settings_keys": []}
    mp = os.path.join(c, MANIFEST)
    if os.path.exists(mp):
        man.update(json.load(open(mp)))
    for rel in FILES:
        src, dst = os.path.join(HERE, "claude", rel), os.path.join(c, rel)
        if os.path.exists(dst) and rel not in man["files"]:
            warn(f"{dst} exists and isn't ours: left as is")
            continue
        if os.path.exists(dst) and open(src, "rb").read() == open(dst, "rb").read():
            continue
        act(f"copy {rel}", dry)
        if not dry:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
        if rel not in man["files"]:
            man["files"].append(rel)
    gcfg = os.path.join(c, "hooks", "big_read_guard.json")
    want = {"limit": 24000, "full_read_dirs": [SHARED]}
    if not os.path.exists(gcfg) or json.load(open(gcfg)) != want:
        act("write hooks/big_read_guard.json", dry)
        if not dry:
            os.makedirs(os.path.dirname(gcfg), exist_ok=True)
            json.dump(want, open(gcfg, "w"), indent=2)
        if "hooks/big_read_guard.json" not in man["files"]:
            man["files"].append("hooks/big_read_guard.json")
    sp = os.path.join(c, "settings.json")
    s = json.load(open(sp)) if os.path.exists(sp) else None
    if s is None:
        man["settings_created"] = True
        s = {}
    changed = False
    if "autoCompactWindow" not in s:
        s["autoCompactWindow"] = ours()["autoCompactWindow"]
        man["settings_keys"].append("autoCompactWindow")
        changed = True
    pre = s.setdefault("hooks", {}).setdefault("PreToolUse", [])
    if not any(h.get("command") == HOOK_CMD for e in pre for h in e.get("hooks", [])):
        pre.append({"matcher": "Read", "hooks": [{"type": "command", "command": HOOK_CMD}]})
        man["settings_keys"].append("hooks.PreToolUse.Read")
        changed = True
    if changed:
        act(f"{'create' if man['settings_created'] and not os.path.exists(sp) else 'merge into'} settings.json", dry)
        if not dry:
            if os.path.exists(sp) and not os.path.exists(sp + ".openbot-lean.bak"):
                shutil.copy2(sp, sp + ".openbot-lean.bak")
            json.dump(s, open(sp, "w"), indent=2)
    if not dry:
        man["installed"] = time.strftime("%Y-%m-%d %H:%M")
        json.dump(man, open(mp, "w"), indent=2)


def claude_uninstall(a, dry):
    c = os.path.join(a, ".claude")
    mp = os.path.join(c, MANIFEST)
    if not os.path.exists(mp):
        return
    man = json.load(open(mp))
    for rel in man.get("files", []):
        p = os.path.join(c, rel)
        if os.path.exists(p):
            act(f"remove {rel}", dry)
            if not dry:
                os.remove(p)
    sp = os.path.join(c, "settings.json")
    if os.path.exists(sp):
        s = json.load(open(sp))
        if "autoCompactWindow" in man.get("settings_keys", []):
            s.pop("autoCompactWindow", None)
        pre = s.get("hooks", {}).get("PreToolUse", [])
        pre[:] = [e for e in pre if not any(h.get("command") == HOOK_CMD for h in e.get("hooks", []))]
        if not pre:
            s.get("hooks", {}).pop("PreToolUse", None)
        if not s.get("hooks"):
            s.pop("hooks", None)
        act("remove our keys from settings.json" + (" (and the file: we created it, nothing else left)" if man.get("settings_created") and not s else ""), dry)
        if not dry:
            if man.get("settings_created") and not s:
                os.remove(sp)
            else:
                json.dump(s, open(sp, "w"), indent=2)
    for sub in ("agents", "hooks"):
        p = os.path.join(c, sub)
        if not dry and os.path.isdir(p) and not os.listdir(p):
            os.rmdir(p)
    if not dry:
        os.remove(mp)


# ---------- Codex agents: one global config.toml (OpenBot's Codex app-server reads it) ----------
def codex_paths():
    return os.path.join(CODEX, "config.toml")


def strip_block(t):
    return re.sub(rf"{re.escape(BEGIN)}.*?{re.escape(END)}\n?\n?", "", t, flags=re.S)


def codex_install(dry):
    p = codex_paths()
    if not os.path.isdir(CODEX):
        warn(f"{CODEX} not found: Codex part skipped")
        return
    t = open(p).read() if os.path.exists(p) else ""
    snippet = open(os.path.join(HERE, "codex", "config-snippet.toml")).read()
    base = strip_block(t)
    for key in ("model_auto_compact_token_limit", "tool_output_token_limit"):
        if re.search(rf"^\s*{key}\s*=", base, re.M):
            warn(f"{p} already sets {key} itself: kept yours, block not added")
            return
    new = snippet + "\n" + base      # top-level keys must come before the first [table]
    if new == t:
        return
    act(f"add the openbot-lean block at the top of {p}", dry)
    if not dry:
        if os.path.exists(p) and not os.path.exists(p + ".openbot-lean.bak"):
            shutil.copy2(p, p + ".openbot-lean.bak")
        open(p, "w").write(new)


def codex_uninstall(dry):
    p = codex_paths()
    if os.path.exists(p) and BEGIN in open(p).read():
        act(f"remove the openbot-lean block from {p}", dry)
        if not dry:
            t = strip_block(open(p).read())
            open(p, "w").write(t)


# ---------- --check: is it installed, and does OpenBot still work the way this mod relies on? ----------
def check():
    print("OpenBot")
    agents = agent_dirs()
    (ok if agents else warn)(f"{len(agents)} agent folders in {AGENTS}")
    claude_rt = sorted(glob.glob(os.path.join(OBCONF, "provider-runtimes", "claude", "*", "*")))
    codex_rt = sorted(glob.glob(os.path.join(OBCONF, "provider-runtimes", "codex", "*", "*")))
    print(f"  info  Claude Code runtime: {os.path.basename(claude_rt[-1]) if claude_rt else 'not found'}; "
          f"Codex runtime: {os.path.basename(codex_rt[-1]) if codex_rt else 'not found'}")
    # OpenBot must start Claude Code inside the agent folder with project settings on, or .claude/ is ignored
    seen = False
    for pid in os.listdir("/proc") if os.path.isdir("/proc") else []:
        try:
            cmd = open(f"/proc/{pid}/cmdline", "rb").read().split(b"\0")
            cwd = os.readlink(f"/proc/{pid}/cwd")
        except Exception:
            continue
        if any(b"provider-runtimes/claude" in x for x in cmd[:1]):
            seen = True
            src = next((x.decode() for x in cmd if x.startswith(b"--setting-sources")), "")
            good = cwd.startswith(AGENTS) and ("project" in src or not src)
            (ok if good else warn)(f"running Claude agent: cwd {cwd}, {src or 'default setting sources'}"
                                   + ("" if good else " -> .claude/ may be ignored: OpenBot changed how it starts Claude"))
    if not seen:
        print("  info  no Claude agent running now: start one and run --check again to verify how OpenBot launches it")
    if codex_rt:
        exe = os.path.join(codex_rt[-1], "bin", "codex")
        try:
            b = open(exe, "rb").read()
            for key in (b"model_auto_compact_token_limit", b"tool_output_token_limit"):
                (ok if key in b else warn)(f"Codex knows {key.decode()}" + ("" if key in b else ": the setting may be ignored"))
        except Exception as e:
            warn(f"can't read {exe}: {e}")
    print("Installed")
    for a in agents:
        mp = os.path.join(a, ".claude", MANIFEST)
        name = os.path.basename(a)
        if os.path.exists(mp):
            missing = [r for r in json.load(open(mp))["files"] if not os.path.exists(os.path.join(a, ".claude", r))]
            (warn if missing else ok)(f"{name}" + (f": missing {missing} (run install again)" if missing else ""))
        else:
            warn(f"{name}: not installed (run install)")
    p = codex_paths()
    t = open(p).read() if os.path.exists(p) else ""
    (ok if BEGIN in t else warn)(f"Codex block in {p}" if BEGIN in t else f"Codex block missing in {p} (run install)")
    if BEGIN in t:
        try:
            import tomllib
            tomllib.loads(t)
            ok("config.toml parses")
        except ImportError:
            pass
        except Exception as e:
            warn(f"config.toml no longer parses: {e}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--uninstall", action="store_true")
    a = ap.parse_args()
    if a.check:
        return check()
    if not os.path.isdir(AGENTS):
        sys.exit(f"{AGENTS} not found: set OPENBOT_AGENTS_DIR")
    for d in agent_dirs():
        print(os.path.basename(d))
        (claude_uninstall if a.uninstall else claude_install)(d, a.dry_run)
    print("codex")
    (codex_uninstall if a.uninstall else codex_install)(a.dry_run)
    print("done" + (" (dry run, nothing changed)" if a.dry_run else ". New chats pick it up; running chats keep their old settings."))


if __name__ == "__main__":
    main()
