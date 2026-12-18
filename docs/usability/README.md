# Usability test: protocol (D-020)

**Question.** Can the people who will run the gateway use the dashboard to make its decisions
without help? Those decisions are: approving or rejecting a held action, finding out why
something was blocked, lifting a suspension, and changing an agent's rights safely.

**Form.** An online study page (`web/study/`, published next to the dashboard demo at
`numan-ak.github.io/kalkan/study/`). It is the same design as Gözcü's study, so
the two can be compared. The participant opens a link and works alone; there is no moderator.
The page shows the dashboard demo in a frame, with the current task beside it. The demo runs the
gateway's own policy rules on simulated traffic in the browser.

**Steps.**
1. Consent: 18+ confirmation, and exactly what is recorded.
2. Four background questions: work, use of AI assistants, admin experience, security experience.
3. A short briefing on the three agents and the people they work for.
4. Six tasks in the dashboard, each followed by the Single Ease Question (SEQ).
5. SUS (Brooke 1996).
6. UEQ-S (Schrepp et al. 2017).
7. Six trust items (Jian et al. 2000), one attention item, and one question on whether the
   approval screen gave enough information to decide.
8. Three open questions.

**Tasks, and how each is checked.** The demo reports its actions to the page, so most tasks are
checked by what was done, not by what the participant says.

| | Task | Done right when |
|---|---|---|
| G1 | How many requests wait for your decision? | the number given was the pending count at some moment during the task |
| G2 | Open a held request and approve or reject it, with a note | a decision was made with a note |
| G3 | Find the e-mail with a hidden instruction and the agent that read it | M-2003 and the sales assistant |
| G4 | Find the suspended agent and why, then lift the suspension | report bot, invoice enumeration, and the suspension lifted |
| G5 | Remove the sales assistant's right to cancel orders, keep the rest | saved policy: cancel refused, reading orders still allowed |
| G6 | Go back to the previous policy | restored, and cancelling allowed again |

Also recorded per task: time, which dashboard pages were opened, the participant's own "done" or
"could not do it", and every action with its note.

**Participants.** Convenience sample. Three invited for their roles: an IT director (policy and
critical decisions), an IT staff member (daily operation), and a business user who is not
technical (does the screen explain itself?). The link is also shared with classmates and on
LinkedIn. No name, e-mail or IP address is collected; each session has a random code.

**Analysis.** `python scripts/usability_report.py` reads the sheet's CSV export and downloaded
session files. It leaves out repeated codes, test rows, failed attention items and sessions
under five minutes. It reports per task: success, gave up, "said done but was not", median time,
pages opened, and SEQ. It also reports SUS, UEQ-S, trust and the open answers. The raw answers
are not committed. Problems are ranked by severity: blocks the task, slows it, or cosmetic. Each
problem gets a fix or a reason for keeping the design.

**Limits.**
- Unsupervised, so there is no think-aloud. Pages opened and the "done but wrong" count stand in
  for it.
- The demo is simulated.
- A small convenience sample describes this group, not all administrators.

In-person sessions use the same page; see `materials.tr.md`.
