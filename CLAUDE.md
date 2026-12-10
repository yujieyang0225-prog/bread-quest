@AGENTS.md

Claude Code notes:
- Optional skill: copy `claude/skills/bread-quest/` to `~/.claude/skills/` so "show today's jobs", "onboard me",
  "audit my CV" and similar phrases start the right mode from any folder.
- Mail: use a connected Gmail or Outlook connector read-only (search and read threads only; never send, label or
  delete without the candidate's yes), else `mail import`.
- Browser: the job-platform scan may use the built-in browser with sessions the candidate signed in to.
