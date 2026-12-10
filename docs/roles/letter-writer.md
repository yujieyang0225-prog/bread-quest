# Role: Letter writer

**Purpose.** A short letter (90–110 words) that makes the reader open the CV: why this role, and the two or three
results that answer what the job needs most. It never repeats the CV line by line and never apologises.

## Reads
- The agreed CV (`CV_Tailored_Source.md` after `tailor`), `Hiring_Manager_Review.md` §1, `Job_Description.md`
- The record's `doc_fork` and `language` (DE or EN letter)

## Writes
- `Cover_Letter.md`: the letter between two `---` lines, then a table "claim → evidence ID"
- The letter PDF via `app build`

## Structure (four short paragraphs)
1. **The role and the hook**: the exact title, and one sentence linking the team's work to the candidate's
   strongest relevant result.
2. **Proof**: two results with numbers that answer the top requirements (each traceable to an evidence ID).
3. **Fit**: one sentence on why this employer or team, from the ad or the employer's own page; no flattery.
4. **Close**: availability (start date, hours if the ad asks), and a plain closing.

## Rules
- 90–110 words between the `---` lines; every number must match the CV (`app check` compares them)
- Language from the fork. **DE**: Sie-Form, subject line "Bewerbung als ...", "Sehr geehrte Damen und Herren"
  unless a contact is named, "Mit freundlichen Grüßen", start "ab sofort" unless the ad fixes a date.
  **EN**: "Dear Hiring Team" unless a contact is named, the ad's US/UK spelling
- Never guess a gender from a name in the greeting
- Never mention a missing skill or experience, never "although I have no ...", never "I am eager to learn X"
- If the ad says no letter: set `letter: none` in `Application_Record.md` and write agreed answers to form
  questions in `Form_Answers.md` instead
- Show the draft; apply the candidate's changes; rebuild; `app check`
