# Platforms: which AI can do what

The engine is a plain Python command line; any agent that can run a terminal can drive it. What changes between
platforms is which tools the agent has (web search, a browser, a mail connector).

| Platform | How to start | Search sweep | Platform scan | Mail | Documents (CV, letter, PDF) |
|---|---|---|---|---|---|
| **Claude Code** (CLI or desktop) | open the repo; `CLAUDE.md` loads `AGENTS.md`; optional skill in `claude/skills/` | web search | built-in browser | Gmail connector, or `mail import` | full |
| **Codex CLI / Codex in ChatGPT** | open the repo; Codex reads `AGENTS.md` | if web search is enabled | — | `mail import` | full |
| **Cursor, Gemini CLI, other coding agents** | open the repo; point the agent at `AGENTS.md` | if the agent can search | — | `mail import` | full |
| **ChatGPT or Claude in a browser or app (no terminal)** | copy a prompt from `prompts/` into the chat | the chat's own browsing | — | paste emails | text only: paste the result into the workspace files, then run the commands yourself |
| **No AI** | run the commands yourself | — | — | `mail import` + edit `classified.json` | full, you write the text |

Mail without a connector: export your inbox (Gmail: Google Takeout → Mail → `.mbox`; Outlook and Apple Mail: save
messages as `.eml`), then `python3 -m breadquest mail import FILE --since YYYY-MM-DD`. Only messages with
job-search words are kept unless you pass `--all`. No password is ever stored.

Requirements: Python 3.11+. For PDFs: Tectonic (LaTeX) and poppler (`pdftotext`, `pdfinfo`); Chrome only for the
HTML preview path. On macOS: `brew install tectonic poppler`.

Personal data stays in the workspace on your machine. A chat-only setup sends whatever you paste to that chat
service: paste only what the step needs, never IDs, passwords or bank details.
