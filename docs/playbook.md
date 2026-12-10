# Playbook: search, triage, tailoring

The detailed procedure behind AGENTS.md's `today` and `apply` modes. Commands share the prefix
`python3 -m breadquest`. Paths are inside the workspace. The hard rules in AGENTS.md apply throughout.

## 1. Collect
`run` fetches every source in `config/sources.toml` (public job APIs and employer job boards), screens titles
against the search area, role types (`profile.toml` [search] categories) and lanes (`config/lanes.json`), and
registers new roles. Read `output/reports/<today>/candidates.json` and `run-log.md`. Feeds that failed are
coverage gaps: list them in the summary.

### 1b. Web-search sweep (needs a web-search tool)
Rotating searches find roles the feeds miss and, more importantly, companies whose job boards are not tracked yet.
Search results are leads, never proof that a role is open.
- `sweep plan` lists today's queries (id, text, allowed domains). Run each with your web search.
- Open at most about 30 result pages in total. For each result that fits the search:
  - **Company job-board link** (Ashby, Greenhouse, Lever, Personio, SmartRecruiters, Workday, Recruitee,
    BambooHR): `feeds detect URL`; if not tracked, `feeds add URL --name "<Company>" --via websearch:<id>`. It
    tests the feed first and adds only working ones, so the company is monitored from then on.
  - **Employer already tracked with a complete feed** but the role is not in the registry: the posting is stale.
    Do not add it; mention it in the query's note.
  - **Anything else**: open the posting (never log in), follow it to the employer's own page if there is one, and
    `sweep add --query-id <id> --employer "..." --title "<exact title>" --url <url> [--city ...]
    [--category ...] [--employer-page when verified on the employer's own page]`.
- After each query: `sweep log --query-id <id> --results N [--note ...]` (`--error` only if the search failed).
- If anything new was added, run `run` once more.

### 1c. Job-platform scan (needs a browser the candidate signed in to)
`sweep platforms` lists search URLs from `config/platforms.toml` (LinkedIn, StepStone, Indeed, Xing, ...).
Open each once, read the result list (title, company, place, posted date), write the plausible roles as JSON
`[{"employer", "title", "url", "city", "posted"}]` and run `sweep add-batch --query-id <id> --file hits.json`.
Then `sweep log`. A login wall or captcha: `sweep log --error`, stop that platform for the day. No paging scripts,
no signing in. Without a browser: log `--error "no browser"` and go on.

## 2. Triage (read up to about 25 job descriptions per run)
Be inclusive here and selective later.
- Order: new (fresh first), then undated, then older with prescore ≥ 30 (`list --triage lead`).
- Open the employer's page if there is one, confirm the role type and that it is still open, and record it:
  `observe KEY --status employer_live --source <src> --url URL --evidence "..."`.
- **Exclude only hard blockers** (`triage=excluded` with the reason): not one of the chosen role types; outside the
  search area; mandatory internship only when the candidate cannot provide one; unpaid; hours above the profile's
  `max_hours_per_week`; a start date the candidate cannot make; clearly outside every lane.
- **Do not exclude** for a missing skill, missing experience in that exact field, grade wording, or a preferred
  qualification. Those are gaps for the review, not filters.
- **Duplicates**: `merge DUP_KEY KEPT_KEY`.
- **Score** against the evidence: duties 35, skills 35, domain 15, logistics 15 (hours, commute, start, language).
  ≥ 70 shortlist · 50–69 candidate · 30–49 stretch · < 30 excluded. It ranks fit; it is not an offer probability.
- Save: `set KEY triage=... fit_score=N "fit_notes=<2–3 reasons>" "gaps=MUST: ...; NICE: ..." weekly_hours=...
  deadline=YYYY-MM-DD deadline_src=...` (only a deadline the employer states).
- **Document language (the fork).** For every shortlist or candidate role, save the ad text to a file and run
  `lang --file ad.txt --key KEY`. It recommends one of three paths and stores it on the role:

  | Fork | CV | Letter | Typical signal |
  |---|---|---|---|
  | `DE` | German (Lebenslauf, from `resume/master.de.md`) | German (Anschreiben) | German ad, German company, no English-team signal, or the ad asks for German documents |
  | `MIXED` | English | German | German ad but English working language / international team |
  | `EN` | English | English | English ad, or the ad asks for English documents |

  It also notes when the candidate's German (profile `languages`) is below B2 or when fluent German is required.
  The candidate can override it (`set KEY doc_lang=EN`). `today list` shows the fork in the Docs column and
  `app new` follows it. A `DE` fork needs a German master CV once: translate `resume/master.md` with the candidate,
  keeping every evidence ID; until then the folder starts from the English CV (fork `MIXED`).

## 3. Prioritise
Rank by relevance to the candidate's lanes, career value, feasibility (hard requirements, hours, language),
commute, then urgency. Between roles of similar weight, the more recently posted one goes first: early
applications tend to reach a shortlist that is still open. `outcomes` shows whether that holds for this candidate.
`today list` already sorts roles first seen in the last 3 days first, then by fit.

## 4. Tailor one application (with the candidate, one at a time)
1. **Folder**: `app new --key KEY` (or `--employer --title --url` for a pasted ad). Check `app find` first; never
   make a second folder for the same role.
2. **Job_Description.md**: source URL, retrieval date, open-status evidence, hours, required documents, mandatory vs
   preferred requirements, the full ad verbatim. Fill `## Screening keywords`: the ad's hard filters (degree field,
   languages, tools, role type) and key task words in the ad's own spelling. A real gap is listed as
   `term (gap: reason)`, never faked. If the ad cannot be opened, stop: never reconstruct an ad from a title.
3. **Hiring_Manager_Review.md §1–7**: as this role's hiring manager, why would I NOT invite this candidate? Tie each
   point to a requirement and a CV quote or missing evidence; separate blockers from what is normal at this career
   stage; collect factual questions in §6.
4. **CV_Change_Log.md §3**: numbered changes (current → proposed), each with the requirement it serves and its
   evidence IDs. Walk through them with the candidate a few at a time; they approve, change or reject each; new
   facts they add go into the evidence bank first (`evidence new`, then `confirm`).
5. **Screening first**: every screening keyword the evidence supports appears in the CV in the ad's words (tagline,
   profile, Skills or a bullet). Explain niche names on first use ("Atlas, a sensor-fusion library"); the accepted
   words live in `resume/name-glosses.md`. A Skills term outside the master needs a row in `resume/skill-terms.md`.
6. Save the agreed changes as `Tailor_Spec.json` and apply them: `python3 -m breadquest.cv.tailor FOLDER SPEC`.
   Test draft bullets first with `python3 -m breadquest.cv.measure_bullets "..."` (at most two lines each).
7. CV format: one page for students and graduates, 10 pt, each bullet at most two lines and opening with its own
   precise verb, one result per bullet, a short profile that opens with experience, the three most relevant Skills
   rows plus Languages.
8. **Cover_Letter.md** (90–110 words between the two `---` lines), in the fork's letter language (record `language`): claims with a number and
   an evidence ID, no gap, no inferred gender in the greeting. Set `letter: none` in the record if the employer
   asks for none.
9. `app diff FOLDER` (fix every warning) → `app build FOLDER` → show both PDFs → `app check FOLDER` (fix
   failures) → re-review in §8 → `app status FOLDER ready` only when every check passes and the candidate approves.
10. The candidate applies on the employer's site themselves. Form answers they want saved go in `Form_Answers.md`.

## 5. After sending
- "I sent it": `app submit FOLDER --date D` freezes the files (`submitted/<date>/`, read-only, with checksums).
- Events: `app log FOLDER reply|info-request|interview-invite|interview-held|thank-you|rejection|offer|follow-up
  --date D [--at "YYYY-MM-DD HH:MM"] --note "..."`. `mail sync` writes the same events from employer emails.
- Interview prep starts from `submitted/<date>/` (what the recruiter read) and the story bank.

## 6. Weekly
`audit` (coverage: failing or silent feeds, what the sweep found that nothing else did), `outcomes` (interview rate
by posting age, source and fit), `explore stats` if the directions need another look, and a gap tally from the
week's hiring-manager reviews into `output/explore/learning-list.md` (internal only).
