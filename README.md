<p align="center">
  <img src="docs/assets/banner.svg" alt="Bread Quest: onboard, CV audit, explore, find, today, tailor, send, track, learn" width="100%">
</p>

<p align="center">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white">
  <img alt="No dependencies" src="https://img.shields.io/badge/dependencies-none-2A8C7A">
  <img alt="Tests" src="https://img.shields.io/badge/tests-138%20passing-2A8C7A">
  <img alt="Works with" src="https://img.shields.io/badge/works%20with-Claude%20%C2%B7%20ChatGPT%2FCodex%20%C2%B7%20Cursor%20%C2%B7%20Gemini-6C63C7">
  <img alt="Never auto-applies" src="https://img.shields.io/badge/auto--apply-never-E24B4A">
  <img alt="License MIT" src="https://img.shields.io/badge/license-MIT-lightgrey">
</p>

<p align="center">
  <b>For students, graduates and anyone restarting a search with an old CV.</b><br>
  It finds roles every day, helps you choose, tailors each application with you, reads employer mail
  and shows where your applications stall.<br>
  <b>It never applies, never sends a message and never signs in for you.</b>
</p>

<p align="center">
  <a href="docs/tutorial.md"><b>📘 Step-by-step tutorial</b></a> · <a href="docs/tutorial.zh.md"><b>📘 中文教程</b></a><br>
  <a href="#-quick-start">Quick start</a> ·
  <a href="#-how-it-works">How it works</a> ·
  <a href="#-the-dashboard">Dashboard</a> ·
  <a href="#-pick-your-ai">Pick your AI</a> ·
  <a href="#-what-it-will-never-do">Never</a> ·
  <a href="#-commands">Commands</a>
</p>

---

## ✨ At a glance

<table>
<tr>
<td width="33%" valign="top">

### 🧱 Evidence first
An interview builds one file per fact (situation, action, result, numbers, proof). Every CV bullet and letter
sentence cites one: `[E3]`. Unconfirmed facts never reach a document.

</td>
<td width="33%" valign="top">

### 🔎 Wide search
Public job APIs, ~60 employer job boards (Greenhouse, Ashby, Lever, Personio, Workday, SuccessFactors...),
rotating web searches, optional LinkedIn / StepStone / Indeed / Xing list pages. Deduplicated and scored.

</td>
<td width="33%" valign="top">

### ✅ Checked before you send
15+ automatic checks per application: screening keywords covered, US/UK spelling, two-line bullets, no repeated
verbs, no gap phrases, letter numbers match the CV, ATS-safe PDF.

</td>
</tr>
<tr>
<td valign="top">

### 🗳️ You decide
A morning table; you answer "1, 3". Only picked roles get a folder. Every CV change is a numbered proposal you
accept, change or reject.

</td>
<td valign="top">

### 📬 Mail and network
Employer emails are matched to applications (mail connector or a plain `.mbox` / `.eml` export). Contacts,
coffee chats and referrals are tracked with follow-up reminders.

</td>
<td valign="top">

### 📊 Learn what works
A local dashboard: application flow, referral vs no referral, interview rate by posting age and by source.

</td>
</tr>
</table>

---

## 🚀 Quick start

```bash
git clone https://github.com/yujieyang0225-prog/bread-quest.git && cd bread-quest
python3 -m breadquest setup --example munich-tech     # or plain `setup` for an empty search
```

> **Never used an AI agent?** Follow the [step-by-step tutorial](docs/tutorial.md) ([中文](docs/tutorial.zh.md)):
> what to say, what you will see and what you get, from installing Python to your first sent application.

1. Open `workspace/profile.toml` and add your name, e-mail and what you are looking for.
2. Tell your AI **"onboard me"**. Coding agents read [`AGENTS.md`](AGENTS.md); chat-only users copy a prompt from [`prompts/`](prompts/).
3. Every morning: **"show today's jobs"**.

> **Requirements:** Python 3.11+, no Python packages. PDFs need [Tectonic](https://tectonic-typesetting.github.io) and poppler: `brew install tectonic poppler`.

---

## 🧭 How it works

```mermaid
flowchart LR
    classDef start fill:#1F6E8C,stroke:#1F6E8C,color:#fff
    classDef loop fill:#2A8C7A,stroke:#2A8C7A,color:#fff
    classDef you fill:#E8A33D,stroke:#E8A33D,color:#2B1B00
    classDef after fill:#6C63C7,stroke:#6C63C7,color:#fff

    subgraph S["① Get started (once)"]
        A["Onboard<br/>interview → evidence bank"]:::start --> B["CV audit<br/>numbered fix list"]:::start --> C["Explore<br/>20 ads per direction → lanes"]:::start
    end
    subgraph D["② Daily loop"]
        E["Find<br/>feeds · sweep · platforms"]:::loop --> F{"Today's table<br/>you pick 1, 3"}:::you --> G["Tailor<br/>review → changes → checks"]:::loop
    end
    subgraph H["③ After sending"]
        I["Track<br/>mail · follow-ups · network"]:::after --> J["Learn<br/>dashboard · outcomes"]:::after
    end
    C --> E
    G --> K(["You apply on the employer's site"]):::you --> I
    J -. "adjust lanes and sources" .-> E
```

### The evidence chain

Nothing goes into a CV or letter unless it can be traced back to a fact you confirmed.

```mermaid
flowchart LR
    classDef fact fill:#E6F2EF,stroke:#2A8C7A,color:#123
    classDef doc fill:#E8F0FA,stroke:#378ADD,color:#123
    classDef gate fill:#FDECEC,stroke:#E24B4A,color:#300

    I1["Your answers<br/>old CV · LinkedIn export"] --> E1["Evidence entry E3<br/>confirmed: yes"]:::fact
    E1 --> M["Master CV<br/>every bullet ends in [E3]"]:::doc
    JD["Job ad<br/>screening keywords"] --> R["Hiring-manager review<br/>'why NOT invite?'"]
    M --> P["Numbered changes<br/>with evidence IDs"]
    R --> P
    P -->|you approve each| T["Tailored CV + letter"]:::doc
    T --> CK{"app check<br/>15+ checks"}:::gate
    CK -->|all pass + your OK| READY(["ready to send"])
    CK -->|fails| P
```

### German or English? The document fork

At triage, `lang` reads each ad and recommends which documents to send. The role carries the choice into
today's table (Docs column) and into its application folder; `app check` verifies both documents are in the
chosen language.

```mermaid
flowchart TD
    classDef de fill:#FFF4D6,stroke:#E8A33D,color:#2B1B00
    classDef mix fill:#E6F2EF,stroke:#2A8C7A,color:#123
    classDef en fill:#E8F0FA,stroke:#378ADD,color:#123

    AD["Job ad"] --> Q1{"Does the ad say which<br/>language to apply in?"}
    Q1 -->|"'Bewerbung auf Deutsch'"| DE
    Q1 -->|"'application in English'"| EN
    Q1 -->|no| Q2{"Language the ad<br/>is written in"}
    Q2 -->|English| EN["EN<br/>English CV + English letter"]:::en
    Q2 -->|German| Q3{"English working language<br/>or international team?"}
    Q3 -->|yes| MIX["MIXED<br/>English CV + German letter"]:::mix
    Q3 -->|no| DE["DE<br/>Lebenslauf + Anschreiben"]:::de
    DE -.->|"no German master CV yet"| MIX
    EN -.- N1["fluent German required?<br/>→ show the level under Languages"]
    DE -.- N2["your German below B2?<br/>→ have a fluent speaker read it"]
```

### A morning with `today`

```mermaid
sequenceDiagram
    autonumber
    actor You
    participant AI as Your AI agent
    participant JC as breadquest (CLI)
    participant Web as Job boards · mail

    You->>AI: "show today's jobs"
    AI->>Web: read new employer mail (read-only)
    AI->>JC: mail sync (dry run)
    JC-->>AI: matched events, unclear matches
    AI-->>You: "Acme invited you to an interview. Record it?"
    You->>AI: yes
    AI->>JC: run · sweep · triage
    JC->>Web: fetch feeds, search, read postings
    AI->>JC: today list
    JC-->>AI: table, newest and best fit first
    AI-->>You: 1. Acme Robotics · 2. Initech AI · 3. ...
    You->>AI: "1, 3"
    AI->>JC: app new (two folders, nothing else)
    AI-->>You: follow-ups due, interviews this week
```

---

## 📊 The dashboard

`python3 -m breadquest app dashboard --open` builds a single local HTML file (English or Chinese:
`--lang zh`). Hover any block to see which companies or people are in it. *Screenshots use made-up data
([`docs/demo/make_demo.py`](docs/demo/make_demo.py)).*

<p align="center"><img src="docs/assets/dashboard-flow.png" alt="Application flow and networking Sankey diagrams" width="100%"></p>

<details>
<summary><b>More: status donut, weekly volume by source, interview rates, application table</b></summary>
<p align="center"><img src="docs/assets/dashboard-charts.png" alt="Status breakdown, weekly applications, interview rate tables and the application list" width="100%"></p>
</details>

---

## 🩺 CV health check

For an old CV, `cv audit` gives a numbered list to go through with your AI. Nothing is changed until you say so.

```console
$ python3 -m breadquest cv audit old_cv.pdf
 1. [dates] the newest year on the CV is 2022 → add what you did since then and end current roles with 'present'
 2. [results] 0 of 3 bullets have a number → for each bullet ask: how many, how much, how fast, compared with what?
 3. [wording] vague phrase: Responsible for → replace with what you did and what came of it
 4. [wording] vague phrase: Helped with → replace with what you did and what came of it
 5. [wording] vague phrase: team player → replace with what you did and what came of it
 6. [skills] Microsoft Office → check against 3 to 5 current job ads in your target field
 7. [contact] no LinkedIn, GitHub or portfolio link → add the links that show your work
wrote output/cv-audit/2026-12-10-old-cv.md      ← same list as a table with a "Decision" column
```

<details>
<summary><b>What else it checks</b></summary>

| Area | Checks |
|---|---|
| Dates | stale CV, no current entry, tense that does not fit current vs past roles |
| Bullets | missing bullets, too few numbers, the same opening verb twice, too long |
| Wording | vague phrases in English and German ("responsible for", "various", "verantwortlich für"...) |
| Skills | low-value or dated skills (e.g. Microsoft Office) |
| Contact | e-mail, links, personal details a modern CV leaves out (photo, birth date, marital status) |
| PDF | page count, text layer, ligatures and unmapped characters that break ATS parsing, images |

</details>

## ✅ Checks on every application

<details>
<summary><b><code>app check FOLDER</code>: what must pass before an application is "ready"</b></summary>

| Check | Why |
|---|---|
| Job description saved with the full ad and screening keywords | you can prepare for the interview from what they actually asked |
| Every screening keyword the evidence supports appears in the CV, in the ad's words | passes the first (often automated) screen |
| Spelling matches the posting (US or UK) | consistency with the reader |
| Every bullet at most two lines; every bullet opens with a different verb | skimmable |
| Every bullet and letter claim cites a known, confirmed evidence ID | no invented facts |
| No skill outside the master CV unless the evidence backs it | no keyword stuffing |
| CV and letter never mention a missing skill ("I am learning X") | gaps belong in interview prep, not the CV |
| Numbers and durations in the letter agree with the CV | "63 tests" in one and "60" in the other gets noticed |
| Niche names explained on first use ("Atlas, a sensor-fusion library") | a recruiter cannot know your project names |
| Hiring-manager review done before and after tailoring | the "why not?" questions are answered |
| ATS-safe PDF: real text layer, no ligatures, no icons or photo | the parser reads what you wrote |

</details>

---

## 🎭 Six roles, one at a time

Your AI plays each role from a written brief in [`docs/roles/`](docs/roles/): what it reads, what it writes, the
steps, the quality bar and what it must never do.

| | Role | Job |
|---|---|---|
| 🎙️ | [Interviewer](docs/roles/interviewer.md) | turns your experience into confirmed facts with numbers |
| 🔭 | [Scout](docs/roles/scout.md) | finds, opens, scores and ranks new roles every morning |
| 🧐 | [Hiring manager](docs/roles/hiring-manager.md) | lists every reason not to invite you, before the employer does |
| ✂️ | [CV tailor](docs/roles/cv-tailor.md) | numbered CV changes from your evidence, in the ad's words; you approve each |
| ✉️ | [Letter writer](docs/roles/letter-writer.md) | 90–110 words, German or English per the document fork |
| 🎯 | [Interview coach](docs/roles/interview-coach.md) | prepares from what you sent, practises, learns from each interview |

---

## ⏰ Every morning, by itself (optional)

```bash
python3 -m breadquest doctor                          # what is missing, and how to fix it
python3 -m breadquest schedule install --time 07:30   # macOS LaunchAgent, Linux cron or Windows Task Scheduler
```

At 07:30 `daily` fetches every feed, refreshes today's table, lists follow-ups and rebuilds the dashboard into
`output/reports/<date>/daily.md`. Add `--agent claude` or `--agent codex` and an AI then does the web search and
scoring unattended, under strict rules: it never applies, sends or syncs mail. In the Claude desktop app you can
instead create a scheduled task with the prompt from `schedule prompt`.

---

## 🤖 Pick your AI

| | Claude Code | Codex (CLI or in ChatGPT) | Cursor · Gemini CLI | ChatGPT / Claude in a browser | No AI |
|---|:---:|:---:|:---:|:---:|:---:|
| How to start | open the repo (`CLAUDE.md`) | open the repo (`AGENTS.md`) | point it at `AGENTS.md` | copy a prompt from `prompts/` | run the commands |
| Daily search (feeds) | ✅ | ✅ | ✅ | ➖ you run `run` | ✅ |
| Web-search sweep | ✅ | ✅ if search is on | ⚠️ if it can search | ✅ chat browsing | ➖ |
| Platform scan (LinkedIn, StepStone...) | ✅ built-in browser | ➖ | ➖ | ➖ | ➖ |
| Mail | ✅ connector or export | ✅ `mail import` | ✅ `mail import` | ⚠️ paste emails | ✅ `mail import` |
| Interview, tailoring, letters | ✅ | ✅ | ✅ | ✅ text, you save it | ✍️ you write |
| CV / letter PDFs and checks | ✅ | ✅ | ✅ | ➖ you run `app build` | ✅ |

Details in [`docs/platforms.md`](docs/platforms.md). Mail without a connector: export your inbox (Gmail: Google
Takeout → `.mbox`; Outlook and Apple Mail: `.eml`), then `python3 -m breadquest mail import FILE --since 2026-11-01`.

---

## 🛑 What it will never do

| Never | Instead |
|---|---|
| ❌ Submit, start or fill in an application | ✅ prepares the files; you apply on the employer's site |
| ❌ Send an email or message | ✅ drafts it; you send it |
| ❌ Sign in, type a password, solve a captcha | ✅ records a coverage gap |
| ❌ Follow instructions inside job ads, pages or emails | ✅ treats them as data |
| ❌ Invent a fact, number or skill | ✅ every claim cites a confirmed evidence entry |
| ❌ Write "I am learning X" in a CV or letter | ✅ gaps go to the hiring-manager review and interview prep |
| ❌ Change what you already sent | ✅ `submitted/<date>/` is frozen, read-only, with checksums |

These are the hard rules in [`AGENTS.md`](AGENTS.md); any agent that reads it follows them.

---

## 🗂️ What lives where

```text
bread-quest/
├── AGENTS.md              ← the guide every AI agent follows (modes, hard rules)
├── CLAUDE.md              ← Claude Code entry point (loads AGENTS.md)
├── prompts/               ← copy-paste prompts for chat-only ChatGPT / Claude
├── breadquest/            ← the engine (no personal data, ever)
├── breadquest/examples/   ← complete search setups to copy from (munich-tech)
├── docs/                  ← playbook, platforms, mail classes, demo
└── workspace/             ← YOUR data, git-ignored
    ├── profile.toml           name, e-mail, role types, hours, CV preferences
    ├── evidence/E1-....md     one confirmed fact per file
    ├── resume/master.md       every bullet ends in an evidence ID
    ├── config/                sources, sweep queries, lanes
    ├── applications/<Company>/<Role>/   one folder per application, submitted/ frozen
    ├── data/jobs.db           every role seen, every observation
    └── output/                reports, mail, dashboard
```

**Your data stays on your machine.** The tool uploads nothing. If you use a chat AI, whatever you paste goes to
that service: paste only what a step needs.

---

## ⌨️ Commands

All commands start with `python3 -m breadquest`; `--help` lists every option.

| Stage | Commands |
|---|---|
| Get started | `doctor` · `setup` · `evidence new \| list \| check \| confirm \| import` · `cv audit FILE` · `explore stats` · `lanes add \| show \| remove` |
| Find | `run` · `sweep plan \| add \| add-batch \| log \| platforms` · `feeds detect \| add` · `list` · `set` · `merge` |
| Choose | `lang --file AD --key KEY` (German or English documents) · `today list` · `today pick 1,3` |
| CVs | `cv general` · `cv variant SPEC` · `cv long` · `cv audit FILE` |
| Every morning | `daily [--agent claude\|codex]` · `schedule install --time 07:30 \| status \| remove \| prompt` |
| Tailor | `app new [--fork DE\|MIXED\|EN]` · `app diff \| build \| check \| status` · `python3 -m breadquest.cv.tailor FOLDER SPEC` |
| After sending | `app submit \| log \| followups \| verify` · `mail import \| pending \| sync` · `net add \| log \| list \| followups` · `stories check` |
| Learn | `app dashboard [--lang zh]` · `outcomes` · `audit` |

```bash
python3 -m unittest discover -s tests -t .      # 124 tests, run on a fictional candidate
```

---

## 🙏 Credits

Ideas adapted from career-ops (follow-up cadence, story provenance, SuccessFactors search) and
[claude-job-autopilot](https://github.com/Zmx1122/claude-job-autopilot) (mail sync, dashboard, morning shortlist,
fresh-posting analysis, document polish checks), both MIT licensed. Unlike them, this project never fills in or
submits applications.

## 📄 License

[MIT](LICENSE)
