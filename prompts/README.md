# Prompts for chat-only use (ChatGPT, Claude.ai, any chat app)

For people who use an AI in a browser or app without a terminal. Each prompt does one step of the workflow and
asks the AI to answer in a fixed format you can save into your workspace. Then run the listed command yourself
(or skip the command and keep the text).

| Step | Prompt | Save the answer to | Then run |
|---|---|---|---|
| Build your evidence | `onboarding.md` | `evidence/E<n>-<name>.md` (one per entry) | `python3 -m breadquest evidence check` |
| Review an old CV | `cv-review.md` (paste the audit table or the CV text) | your notes | — |
| Pick directions | `explore.md` | `output/explore/<direction>/*.md` for the ads | `python3 -m breadquest explore stats` |
| Tailor for one job | `tailor.md` | the application folder's `CV_Change_Log.md`, `Cover_Letter.md` | `app diff`, `app build`, `app check` |
| Sort employer emails | `classify-mail.md` | `output/mail/<date>/classified.json` | `python3 -m breadquest mail sync FILE` |
| Practise an interview | `interview-practice.md` | `interview-prep/question-bank.md` | `stories check` |

Rules every prompt repeats: the AI never invents a fact, never adds a skill you do not have, never mentions a gap in
a CV or letter, and never sends or submits anything.
