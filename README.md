# openbot-lean

Makes [OpenBot](https://github.com/nightly-labs/openbot) agents finish long tasks faster and use less of your plan, whether an agent runs on Claude or on a GPT model (Codex). It changes no OpenBot files: it only adds settings that Claude Code and Codex already support.

## The problem
OpenBot runs each agent with the real Claude Code or Codex CLI. Every model call re-reads the whole chat, and OpenBot keeps one chat going for as long as you use it. Neither CLI compacts that chat until it nears the model's full window, which is about 967k tokens on a 1M-token Claude model. Measured on real agents:

| Agent | Chat size reached | Input re-read | Output written |
|---|---:|---:|---:|
| Claude (Opus), one build-and-fix task | 405k tokens | 48M | 191k |
| GPT (Codex), one chat reused for 15 h | 321k tokens | 21.6M | 49k |

So almost all the time and usage goes to re-reading history, not to the work.

## What it installs
**Codex (GPT) agents.** Two keys go at the top of `~/.codex/config.toml`, inside a marked block:
- `model_auto_compact_token_limit = 160000`: summarise and shrink a chat at 160k tokens.
- `tool_output_token_limit = 12000`: keep at most about 12k tokens of each tool result in the history.

**Claude agents.** These files go into each agent folder's `.claude/`, which OpenBot loads as project settings:
- `settings.json`: `autoCompactWindow: 200000`, plus the hook below. This is merged into the agent's existing settings, never overwriting them.
- `hooks/big_read_guard.py`: blocks a whole read of a text file over about 24 KB and tells the agent to grep, then read only the section it needs. Images, PDFs and your team's shared folder (`~/OpenBot/Shared`) are exempt.
- `agents/frame-checker.md`: a Sonnet helper agent. It opens images and video frames and answers in text, so pictures never enter the main chat.

Agents on GPT ignore `.claude/`, so the Claude part is safe to install everywhere.

## Install
```bash
git clone <this repo> openbot-lean
cd openbot-lean
python3 install.py --dry-run   # shows what would change
python3 install.py
python3 install.py --check
```
It needs only Python 3 and its standard library. It is safe to run again. Run it again after you create a new agent or update OpenBot. New chats pick it up; a chat that is already running keeps its old settings.

Custom locations go in environment variables: `OPENBOT_AGENTS_DIR` (default `~/OpenBot/Agents`), `OPENBOT_SHARED` (default `~/OpenBot/Shared`), `OPENBOT_CONFIG_DIR` (default `~/.config/OpenBot`) and `CODEX_HOME` (default `~/.codex`).

### Ask an agent to install it
> Clone <this repo> into ~/openbot-lean. Read its README and install.py. Run `python3 install.py --dry-run` and show me the output. Install only after I say yes, then run `python3 install.py --check` and report any WARN lines.

## After an OpenBot update
Run `python3 install.py --check`. It checks the assumptions the mod relies on:
- OpenBot still starts Claude agents inside the agent folder with project settings on. Have a Claude agent running when you check.
- The bundled Codex still knows both settings.
- Every agent folder still has the files, and `config.toml` still parses.

A `WARN` line names what changed. If OpenBot ever stops loading the settings, the mod simply stops acting; nothing breaks.

## Uninstall
```bash
python3 install.py --uninstall
```
This removes exactly what was added, using a manifest kept in each agent's `.claude/.openbot-lean.json` and the marked block in `config.toml`. Your own settings stay. Backups made before the first change are kept as `*.openbot-lean.bak`.

## The biggest saving needs no install
Start a new chat for each new task. An agent can't do that for itself. Keep briefs and hand-off notes in files, so a fresh chat starts with everything it needs.

Effort also matters on Claude: at high effort the model thinks about 45% more per call than at medium, and in a long chat that thinking stays in the history. Set effort per agent in OpenBot.

## Tested with
OpenBot 0.81.1, Claude Code 2.1.332, Codex 0.172.0 (Linux). The keys used are documented in Claude Code (`autoCompactWindow`, PreToolUse hooks, `.claude/agents`) and Codex (`model_auto_compact_token_limit`, `tool_output_token_limit`).

MIT licence.
