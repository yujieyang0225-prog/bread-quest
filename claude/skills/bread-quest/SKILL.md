---
name: bread-quest
description: Evidence-first job search with the Bread Quest repo. Use when the user wants to start or restart a job search ("onboard me", "help me update my old CV", "audit my CV"), find which roles fit ("what should I apply for?", "explore directions"), see today's jobs ("show today's jobs", "today", "今天的岗位"), sync employer mail ("check my inbox", "sync mail"), tailor an application (pastes a job ad or link, "apply", "tailor my CV for this", "write a cover letter"), report progress ("I sent it", "I got an interview", "they rejected me"), track networking ("I had a coffee chat with...", "referral"), practise or debrief an interview, or open the dashboard.
---

# Bread Quest (Claude Code)

The repo's `AGENTS.md` is the full guide: hard rules, every mode and its commands. Read it first, every time, and
follow it. This file only maps the user's words to a mode and lists Claude-specific tools.

- Repo: the folder containing `AGENTS.md` and `breadquest/` (ask the user once if you cannot find it).
  Workspace: `$BREADQUEST_HOME` or `<repo>/workspace`.
- Modes: onboard · cv-audit · explore · today · apply · sent/status/reply · practice/debrief · net · dashboard/audit.
- Mail: a connected Gmail/Outlook connector, read-only (search, read). Never send, reply, forward, label or
  delete without the user's explicit yes to that one action. Without a connector: `mail import`.
- Web: WebSearch for the sweep; the built-in browser for the platform scan, only with sessions the user signed in to.
- Never use any tool that applies to jobs automatically.
