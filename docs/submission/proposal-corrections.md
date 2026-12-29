# Factual corrections needed in StillKnows-proposal.md

The proposal has **not** been edited. Line numbers refer to the file as of 28 Dec 2026.

## Wrong or not reproduced

| Line | Proposal says | What running the code shows | Suggested wording |
| --- | --- | --- | --- |
| 5 | Dev 79%, Maya 4% | 81.6% and 4.2%, a week after each one's last answer; five correct answers each | "Dev an 82% chance and Maya 4%" |
| 60 | About 10,400 fibre paths | 9,999 | "about 10,000" |
| 74 | Real wiring 0.437 / 0.196 | 0.340 / 0.178 with settings fixed before scoring. A diffusion ratio of 10, found after seeing results, gives 0.437 / 0.196 | Use 0.340 / 0.178 |
| 75 | Scrambled 0.208 (0.247 best) / −0.035 (−0.005) | 0.134 (0.173) / −0.038 (−0.002) | Use these |
| 76 | Length-matched 0.397 (0.415) / 0.141 (0.161) | 0.296 (0.330) / 0.099 (0.132). No setting tried reproduces the old values | Use these |
| 78 | Real beat every scramble | True for the 800 + 800 primary runs. With 20 length bins, 78 of 800 on 68 regions reached or beat it | Add that caveat |
| 78 | Strictest scrambles share about two-thirds of links | 63% and 66% | Fine as it stands |
| 132 | h = 1.5 days for four same-evening answers; 20.6 days at gaps of 1, 2, 4, 7 | Four same-evening answers: 1.34. Five: 1.53. Gaps of 1, 2, 4, 7 (five answers): 23.85. Four answers at gaps of 1, 2, 4: 11.8 | "five answers in one evening give h = 1.5 days; at gaps of 1, 2, 4 and 7 days, 23.9" |

## Promised but not true of what was built

| Line | Proposal says | Reality |
| --- | --- | --- |
| 33, 40 | Asks "will you know this?" because it improves prediction | The question is asked and stored; the forecast does **not** use it |
| 57–58, 134–144 | Signal spreads from each skill's regions; more overlap means more related | Changed: relatedness now compares only the regions two skills do not share, because the original barely depended on the wiring (correlation with scrambled about 0.999) |
| 71 | (implied) one method | The scramble procedure behind the proposal's figures is not in the repository |
| 102 | "Next: skill tags, relatedness scores, question bank, grader" | All four now exist, plus the app and a Gate A harness (synthetic data only) |
| 112 | Language model scores written answers, checked against human graders | Default grader is keyword matching; the model grader is optional and has not been run against the live service. No human-grader comparison |
| 114 | Sessions stay under ten minutes | No session limit found in the app |
| 116 | Accuracy reported separately for low prior scores | Not implemented in the harness |

## Should be added

- The scheduler simulation: it usually does not beat cramming or fixed spacing on a shared quiz date ([docs/EVALUATION.md](../EVALUATION.md)). Lines 7 and 42 describe the schedule without this.
- AI use (line 158) should also cover writing the code and learning content.

## Not re-verified

Checked for this review: the NAGB 2022 GPA and math statements (press release), and the Roediger and Bastani abstracts (PubMed). All other citations and figures in the proposal were not re-checked. The proposal itself says several were read through automated summaries.
