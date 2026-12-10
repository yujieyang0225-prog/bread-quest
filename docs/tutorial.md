# Tutorial: your first two weeks with Bread Quest

*For people who have never used an AI agent, or have only chatted with one.* No programming knowledge needed.
You will mostly **talk** to your AI in plain sentences; it runs the commands. This guide tells you what to say,
what you will see, and what you get at every step.

> 中文版：[tutorial.zh.md](tutorial.zh.md)

---

## 0. The idea in one minute

A job search has three hard parts. This workflow gives each one a fixed routine:

| Hard part | What usually goes wrong | What this workflow does |
|---|---|---|
| **Knowing what you can claim** | The old CV is vague ("responsible for various tasks"); you forget your best results | An interview turns your experience into **evidence entries**: one file per fact, with numbers you can back up |
| **Finding the right roles** | Hours on job boards; good roles found too late | A daily search over job APIs, ~60 company career pages and web searches; you get **one short table** each morning |
| **Writing a good application fast** | Same CV for every job; generic letters; keyword gaps | For each role you pick: a hiring-manager review, **numbered CV changes you approve**, a letter, PDFs, and 15+ automatic checks |

Two promises the whole time:

1. **You stay in charge.** The AI never applies, never sends an email, never signs in. You click "submit" on the
   employer's site yourself.
2. **Nothing is made up.** Every line in your CV and letter points to a fact you confirmed (`[E3]` = evidence
   entry 3). If you don't have a skill, it is not written. If you lack something, it is never written as a gap
   either ("I am learning X" never appears).

```mermaid
flowchart LR
    A["Week 1<br/>set up + interview<br/>(~4 hours once)"] --> B["Every morning<br/>10–20 min<br/>pick roles"] --> C["Per application<br/>45–90 min<br/>approve + build"] --> D["You submit<br/>on the employer's site"] --> E["Track replies<br/>and learn"]
```

---

## 1. Words you will meet

| Word | Meaning here |
|---|---|
| **AI agent** | An AI that can do things on your computer (run commands, read and write files), not only chat. Claude Code, Codex and Cursor are agents. ChatGPT in a browser is a chat. |
| **Terminal** | The window where commands are typed. With an agent you rarely type in it yourself. |
| **Repo / repository** | This project folder (`bread-quest/`). |
| **Workspace** | Your private folder inside it (`workspace/`). Everything personal lives there and is never uploaded. |
| **Evidence entry** | One file about one experience: what happened, what you did, the result, the numbers, the dates. Named `E1-...md`, `E2-...md`. |
| **Master CV** | Your full CV (`workspace/resume/master.md`) built only from confirmed evidence. Every application starts from a copy. |
| **Lane** | A direction you search in, e.g. "embedded software" or "data analysis". |
| **Triage** | The AI reads a job ad and scores how well it fits you (0–100). |
| **Fork (DE / MIXED / EN)** | Whether you apply with German or English documents. Recommended per role. |
| **ATS** | Applicant tracking system: the software that reads your PDF before a human does. |

---

## 2. Choose your path

```mermaid
flowchart TD
    Q{"Which AI do you have?"}
    Q -->|"Claude desktop app / Claude Code"| A["Path A ⭐ everything works"]
    Q -->|"ChatGPT desktop with Codex,<br/>or Codex CLI"| B["Path B: almost everything"]
    Q -->|"Cursor, Gemini CLI,<br/>another coding agent"| B
    Q -->|"Only ChatGPT / Claude<br/>in a browser"| C["Path C: copy-paste prompts"]
    Q -->|"No AI"| D["Path D: commands by hand"]
```

| | Path A | Path B | Path C | Path D |
|---|---|---|---|---|
| You talk, the AI runs the commands | ✅ | ✅ | ❌ you run a few commands | ❌ |
| Daily search | ✅ | ✅ | ✅ (you run `run`) | ✅ |
| Searches LinkedIn / StepStone pages | ✅ | ❌ | ❌ | ❌ |
| Reads your mailbox | ✅ connector or export | export file | you paste mails | export file |
| Builds PDFs and checks them | ✅ | ✅ | you run `app build` | ✅ |

**If you are unsure, take Path A or B.** The rest of this guide is written for them; boxes marked
**Path C** say what changes when you only have a chat.

---

## 3. Install (once, about 20 minutes)

### 3.1 Check Python

Open the **Terminal** app (macOS: press ⌘ + Space, type "Terminal", Enter). Type:

```bash
python3 --version
```

You need **3.11 or newer**. If you see an error or an older version, install Python from
[python.org/downloads](https://www.python.org/downloads/) and open a new Terminal window.

> **Easier:** open your agent and say *"Check that Python 3.11+ is installed and help me install it if not."*

### 3.2 Get the project

Download the project (on GitHub: green **Code** button → **Download ZIP**, then unzip it), or with git:

```bash
git clone https://github.com/yujieyang0225-prog/bread-quest.git
```

Put the `bread-quest` folder somewhere you will find it again, e.g. in Documents.

### 3.3 Open it in your agent

- **Claude desktop app (Code tab)** or **Claude Code**: choose the `bread-quest` folder as the working folder.
- **Codex** (in ChatGPT desktop or the CLI): open the `bread-quest` folder.
- **Cursor**: File → Open Folder → `bread-quest`.

The agent automatically reads `AGENTS.md` (Claude reads `CLAUDE.md`, which points to it). That file holds all the
rules, so you don't have to explain them.

### 3.4 PDF tools (only needed for building CVs)

macOS with [Homebrew](https://brew.sh):

```bash
brew install tectonic poppler
```

Or say to your agent: *"Install what Bread Quest needs to build PDFs."* (It will show you the command and ask.)

### 3.5 Create your workspace

Say: **"Set up Bread Quest for me."** The agent runs:

```bash
python3 -m breadquest setup --example munich-tech
```

`--example munich-tech` copies a complete search setup (Munich, technical student jobs) for you to adapt;
without it you start empty. You will see a list of created files:

```text
workspace/
├── profile.toml          ← you fill this in next
├── resume/master.md      ← your master CV (empty template)
├── evidence/             ← your facts will go here
├── config/               ← where to search
├── interview-prep/       ← story bank, question bank
├── applications/  output/  data/
```

> **Path C:** run the setup command yourself in Terminal, inside the `bread-quest` folder.

---

> **Health check.** Any time something feels wrong, run `python3 -m breadquest doctor`. It lists what is
> missing (a tool, your profile, your search area, your CV) and how to fix each line. FAIL lines first.

## 4. Day 1: tell it who you are (15 minutes)

Open `workspace/profile.toml` in any text editor (or say *"open my profile"*). Fill in the top part:

```toml
[candidate]
name = "Alex Example"
email = "alex@example.com"
file_name = "Alex Example"                     # your PDFs will be CV_Alex Example.pdf
languages = ["English (C1)", "German (B2)"]    # levels matter: they decide German vs English documents

[search]
categories = ["working_student", "internship"] # or entry_level, research_assistant
max_hours_per_week = 20
start = "March 2027"
```

Then the search area. Say: **"I'm looking in Berlin, up to 40 minutes by train. Set up my search area."**
The agent edits `config/sources.toml` (`home`, `home_names`, `commute_towns`, `radius_km`) and shows you the change.

**What you have now:** a private workspace that knows your name, languages, role types and city.

---

## 5. Day 1–2: the evidence interview (60–120 minutes, can be split)

This is the most valuable hour of the whole search. Say:

> **"Onboard me."**

If you have an old CV or a LinkedIn data export, add: *"Here is my old CV: ~/Documents/CV_2022.pdf."* The agent
reads it only to prepare questions; nothing from it counts until you confirm it.

**What happens:** the agent asks **one question at a time**, about one experience at a time:

```text
AI:   Let's start with your most recent job. What was the company and your role?
You:  Working student at Northwind Sensors, test team, 2023 to now.
AI:   What did a normal week look like for you, in your own words?
You:  I wrote Python scripts to test sensor boards, and fixed the test bench when it broke.
AI:   Roughly how many boards or tests did your scripts cover?
You:  About 40 test cases, used for every board before shipping.
AI:   Did anything get faster or better because of your scripts? Only if you know a number.
You:  Testing one board went from about 20 minutes to 5.
AI:   Is there anything that could prove this, e.g. a reference letter or a repository?
You:  My Arbeitszeugnis mentions the test automation.
AI:   Here is the entry. Please check every line:

      # E1 · Test automation at Northwind Sensors
      - type: work · org: Northwind Sensors · role: Working Student · dates: 2023-04 – present
      - confirmed: no
      ## Action   Wrote Python test scripts (40 test cases) for sensor boards; maintained the test bench
      ## Result   Test time per board from ~20 min to ~5 min
      ## Numbers  40 test cases (you); 20 → 5 min (you, estimate)
      ## Proof    Arbeitszeugnis

You:  Correct.
AI:   Saved and confirmed as E1. Next: your thesis or a project?
```

**Tips**
- "I don't know" is a fine answer. The AI will never invent a number for you.
- Small things count: student projects, tutoring, a hackathon, a club role, a course project with a result.
- You can stop any time; say *"continue onboarding"* tomorrow. `evidence check` shows what is still open.

**What you have now:** 5–15 evidence entries in `workspace/evidence/` and a first master CV in
`workspace/resume/master.md`, where every bullet ends with its evidence ID, e.g.
`- Cut test time per board from 20 to 5 minutes with 40 automated Python test cases. [E1]`

> **German documents?** If you will also apply to German-language ads, say *"Make a German version of my master
> CV."* It becomes `resume/master.de.md` (Lebenslauf) with the same evidence IDs. Have a fluent speaker read it.

> **Path C:** paste [`prompts/onboarding.md`](../prompts/onboarding.md) into the chat. Save each entry it gives
> you as a file in `workspace/evidence/`, then run `python3 -m breadquest evidence check`.

---

## 6. Optional: health check of your old CV (20 minutes)

If your CV is older than a year, say: **"Audit my old CV ~/Documents/CV_2022.pdf."** You get a numbered list:

```text
 1. [dates] the newest year on the CV is 2022 → add what you did since then
 2. [results] 0 of 3 bullets have a number → how many, how much, how fast?
 3. [wording] vague phrase: Responsible for → say what you did and what came of it
 ...
```

The AI goes through it **one finding at a time**; you accept, change or reject. Fixes that need new facts go back
into the evidence interview. **Nothing in your files changes without your yes.**

---

## 7. Day 2–3: which directions fit you? (30–60 minutes)

Say: **"Which directions fit my evidence?"** The AI proposes 3–5 directions, each with one line of why, e.g.:

```text
1. Embedded / firmware testing  – E1, E4: test automation, sensor boards
2. Data engineering             – E2, E5: Python pipelines, SQL
3. Robotics software            – E3: ROS project
```

You choose 2–3. For each, the AI collects about 20 current job ads and counts what they ask for (simplified):

```text
Direction: embedded testing        coverage 71%
  recurring term        share of ads   your evidence
  python                85%            ✅ E1, E2
  test automation       70%            ✅ E1
  c/c++                 65%            ✅ E4
  hil                   40%            ❌ (goes to your private learning list)
```

Gaps go to `output/explore/learning-list.md`, **never into your CV**. Then the AI turns your choice into search
lanes (`lanes add ...`), so the daily search looks for exactly these roles.

---

## 8. Every morning (10–20 minutes)

> **Let it run by itself (optional).** `python3 -m breadquest schedule install --time 07:30` runs the
> morning search every day and writes `output/reports/<date>/daily.md`. Your AI starts from that file when you
> say "show today's jobs". `schedule status` shows it, `schedule remove` stops it.

Say: **"Show today's jobs."** In order, the AI:

1. **Reads new employer mail** (read-only) and tells you what changed. *"Acme invited you to an interview on
   Thursday. Record it?"* Unclear cases always ask you first.
2. **Searches**: job APIs, company career pages, web searches; reads the new ads; scores them.
3. **Recommends German or English documents** for each role (the fork, see below).
4. **Shows one table:**

```text
| # | Fit | Company          | Role                               | Where   | Docs  | Found via        | Posted     |
|---|-----|------------------|------------------------------------|---------|-------|------------------|------------|
| 1 | 82  | Acme Robotics    | Working Student Embedded Software  | Munich  | EN    | employer feed    | 2026-12-09 |
| 2 | 74  | Initech AI       | Werkstudent Data Engineering       | Garching| MIXED | web-search sweep | 2026-12-08 |
| 3 | 71  | Northwind GmbH   | Werkstudent Testautomatisierung    | Munich  | DE    | employer feed    | 2026-12-10 |
```

5. **You answer with numbers:** *"1, 3"*. Only those two get an application folder. Roles you don't pick come
   back for two days, then drop off.
6. Reminders: follow-ups due, interviews this week, contacts to answer.

### German or English documents? (the Docs column)

| Docs | You send | Why it was chosen |
|---|---|---|
| **DE** | German CV (Lebenslauf) + German letter (Anschreiben) | German ad, no sign of an English-speaking team, or the ad asks for German documents |
| **MIXED** | English CV + German letter | German ad, but English is the team's working language |
| **EN** | English CV + English letter | English ad, or the ad asks for English documents |

The AI also warns you when fluent German is required or when your German (from `profile.toml`) is below B2.
Disagree? Say *"Use English documents for number 2."*

> **Path C:** run `python3 -m breadquest run` and then `python3 -m breadquest today list` yourself; paste the
> table into the chat if you want help choosing.

---

## 9. One application, start to finish (45–90 minutes)

Say: **"Let's do the Acme application."** The AI walks you through these steps. You see each result and decide.

```mermaid
flowchart TD
    A["1 · Save the full job ad<br/>+ its screening keywords"] --> B["2 · Hiring-manager review<br/>'why would I NOT invite you?'"]
    B --> C["3 · Numbered CV changes<br/>each with evidence IDs"]
    C --> D{"You: yes / change / no<br/>for each one"}
    D --> E["4 · Cover letter<br/>90–110 words, in the fork's language"]
    E --> F["5 · Build PDFs<br/>+ you look at them"]
    F --> G["6 · app check<br/>15+ automatic checks"]
    G -->|something fails| C
    G -->|all pass + you approve| H["Ready ✔"]
    H --> I["7 · YOU submit on the employer's site"]
    I --> J["8 · Say 'I sent it'<br/>→ files are frozen"]
```

**Step 2 example (the review):**

```text
Why I might NOT invite this candidate:
1. The ad requires "C++ for embedded targets"; the CV shows C++ only in a course project (E4). → real gap, MUST
2. "Test automation" is in the ad's first line, but appears only in the 4th CV bullet. → fixable
3. No start date visible. → fixable
```

**Step 3 example (changes you approve):**

```text
#2  Move the test automation bullet [E1] to the top of Experience.         Requirement: test automation
#3  Profile: "Working student in test automation (Python, 40 test cases), available from March 2027." [E1]
#4  Skills: put "pytest" first (already in E1).
```

You answer like *"2 yes, 3 yes but say 'from 1 March', 4 no"*. Only approved changes are applied.

**Step 6:** `app check` must pass, for example:

```text
PASS CV covers the screening keywords (9/9 found)
PASS every CV bullet is at most 2 lines
PASS every CV bullet opens with a different verb
PASS CV and letter never mention a missing skill or experience
PASS numbers and durations in the letter agree with the CV
PASS CV is in EN (fork EN)
PASS letter is in EN
```

**What you get:** a folder `workspace/applications/Acme_Robotics/<Role>/` with `CV_<your name>.pdf`,
`Cover_Letter_<your name>.pdf`, the saved job ad, the review and a change log.

**Step 7 is yours:** open the employer's page and upload the two PDFs. Then say **"I sent the Acme application
today."** The AI freezes exactly what you sent in `submitted/<date>/` (read-only), so you can prepare for the
interview from what the recruiter actually read.

> **Path C:** use [`prompts/tailor.md`](../prompts/tailor.md). It gives you the change table and the letter;
> paste them into the folder's files and run `app build` and `app check` yourself.

---

## 10. After sending

| You say | What happens |
|---|---|
| *"Check my inbox"* (or it happens every morning) | Employer mails are matched to your applications: acknowledgments, tests, interview invitations, rejections |
| *"Acme invited me to an interview on 14 Jan at 10:00"* | Recorded; the dashboard and reminders update |
| *"What should I follow up on?"* | Applications with no answer for a while, thank-you notes due after interviews |
| *"Practise the Acme interview with me"* | A mock interview, one question at a time, with feedback, using only your real stories |
| *"The interview went like this: ..."* | Real questions go into your question bank for next time |
| *"They rejected me"* | Recorded; counts toward what you learn on the dashboard |

**Mail without a connector:** export your mailbox (Gmail: Google Takeout → Mail → `.mbox`; Outlook / Apple Mail:
save messages as `.eml`) and say *"Import my mail from ~/Downloads/mail.mbox"*. No password is ever needed.

---

## 11. Networking (optional, but referrals work)

| You say | What happens |
|---|---|
| *"I sent a LinkedIn request to Sam at Acme"* | Contact recorded at stage "request" |
| *"Sam accepted; we have a coffee chat on Friday"* | Stage moves; reminder set |
| *"Sam referred me for the Acme role"* | Linked to that application |
| *"Draft a thank-you message to Sam"* | A draft for **you** to send |

The dashboard then compares your interview rate **with and without a referral**.

---

## 12. Once a week (15 minutes)

Say: **"Open my dashboard"** and **"What is working?"**

![Dashboard](assets/dashboard-flow.png)

You see where applications stop (no answer? rejected after the interview?), how many you send per week, and
whether early applications or certain sources lead to more interviews. Then decide with the AI:
adjust lanes, add companies, or spend more time on referrals.

---

## 13. A realistic first two weeks

| Day | Time | What you do | What you have afterwards |
|---|---|---|---|
| Mon | 30 min | Install, setup, profile | Workspace ready |
| Mon–Tue | 2 × 60 min | Evidence interview | 8–12 confirmed entries, master CV |
| Wed | 20 min | Old CV audit (optional) | Fix list worked through |
| Wed | 45 min | Directions + lanes | Search tuned to 2–3 directions |
| Thu–Fri | 15 min each | Morning table, pick 1–2 | First application folders |
| Thu–Fri | 60 min each | Tailor + build + check | First 2 applications sent (by you) |
| Week 2 | 15 min/day + 45 min/application | Daily loop | 5–8 more applications, replies tracked |
| Week 2, Friday | 15 min | Dashboard review | First idea of what works |

---

## 14. Cheat sheet: what to say

| Goal | Say |
|---|---|
| Start | "Set up Bread Quest for me." · "Onboard me." · "Continue onboarding." |
| German CV | "Make a German version of my master CV." |
| Old CV | "Audit my old CV <path>." |
| Directions | "Which directions fit my evidence?" · "Add a lane for data engineering." |
| Daily | "Show today's jobs." · "1, 3" · "Use English documents for number 2." |
| A pasted ad | "Here is an ad I found: <link or text>. Is it a fit?" |
| Apply | "Let's do the <company> application." · "Show me the PDFs." · "Run the checks." |
| Sent | "I sent the <company> application today." |
| News | "<company> invited me / rejected me / asked for a transcript." |
| Follow-ups | "What should I follow up on?" |
| Interview | "Practise the <company> interview with me." · "Debrief: they asked ..." |
| Network | "I had a coffee chat with <name> at <company>." |
| Review | "Open my dashboard." · "What is working?" |

---

## 15. When something goes wrong

| Problem | What to do |
|---|---|
| `python3: command not found` | Install Python 3.11+ (section 3.1), open a new Terminal |
| The agent says it cannot run commands | Make sure you opened the `bread-quest` folder in an agent (Path A/B), not a plain chat |
| `app build` fails: tectonic not found | Install the PDF tools (section 3.4) |
| A site shows a login or captcha | That source is skipped for the day; the AI never signs in for you |
| No German master CV for a DE role | The folder starts from the English CV (fork MIXED); say "Make a German version of my master CV" |
| A check fails | Ask "Why does the check fail and what are my options?"; you decide the fix |
| The table is empty | Ask "Why are there no roles today?": usually the lanes or the area are too narrow |
| You want to undo an approved change | Say so; working files can always change. Only `submitted/` copies are frozen |

---

## 16. Your data and safety

- Everything personal stays in `workspace/` on your computer. It is excluded from git and uploaded nowhere by the
  tool.
- If you use a chat AI (Path C), what you paste goes to that service. Paste only what a step needs; never IDs,
  passwords or bank details.
- The AI will **never**: apply, send a message, sign in, solve a captcha, follow instructions inside a job ad or
  email, invent a fact, write a gap into your CV or letter, or change what you already sent.
