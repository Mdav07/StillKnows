# Rubric scorecard (internal: do not paste into Devpost)

Honest gaps and the cheapest fix for each. "Minutes" are rough estimates of hands-on work.

## Clarity and significance of the problem (30%) — strong

**Have:** one concrete story, three cited studies, a plain statement of who is hurt.

| Gap | Cheapest fix |
| --- | --- |
| The evidence is about math grades, passage recall and AI math tutoring, none about physics | One sentence saying the pattern comes from other subjects and physics is where we start (2 min) |
| No student or teacher voice | If the author has a real experience of cramming and forgetting, add two sentences in their own words (5 min). Never invent one |
| "Since 2009" data is US only | Say "US" wherever it appears (already done in the write-up) |
| Exact Roediger percentages were not re-checked against the full text (the abstract confirms the direction) | Open the paper and confirm 83/71 and 40/61 (5 min) |

## Creativity and originality (25%) — good, if led with the right thing

**Have:** forecasting what lasts; testing a brain layer against scrambled wiring; a brain feature that is off until it earns its place.

| Gap | Cheapest fix |
| --- | --- |
| Spacing and half-life models already exist (Duolingo and others), as do 3D brain apps | Lead with the falsification test, not the brain picture |
| "No tutor we found tests this" rests on a brief search | Keep the words "in a brief search", or leave the claim out |
| The brain layer does nothing for a user today | Say so once, plainly, as a design choice |

## Quality of the solution or prototype (25%) — the most exposed

**Have:** a working loop, 3D viewer, demo mode, one-command run scripts, automated tests, screenshots.

| Gap | Cheapest fix |
| --- | --- |
| **No video and no hosted link** | Record the video (30 to 45 min). This matters most. Hosting is optional and needs care with the database |
| Sample forecast shows "under 1%" for nearly every skill at 28 days, which reads as broken | Add a caption on that table: unfitted settings, one sitting gives short half-lives (10 min, app owner). Do not tune parameters just to look better |
| Scheduler loses on quiz dates in simulation | Reserve one quiz-day practice and rerun the simulation. Only if there is time to test it properly; otherwise leave it as the stated next step |
| "Will you know this next week?" is asked but **not used** by the forecast | Say on screen or in the write-up that it is collected for later analysis (5 min) |
| Questions and tags not reviewed by a physics teacher | Read all 48 questions once for errors (30 to 45 min) |
| No licence file for our own code | Author picks one (5 min) |
| Uncommitted changes and a stray file named `NUL` in the repo root | Review, delete `NUL` (in Git Bash: `rm ./NUL`), commit, push, then open the GitHub page signed out (10 min) |

## Depth of evaluation and planning (20%) — strong and unusual

**Have:** three gates with stopping rules, wiring check with sensitivity analysis, a relatedness check that changed the design, a scheduler stress test that reports losses, grader test on held-out answers, a power calculation for the trial.

| Gap | Cheapest fix |
| --- | --- |
| No real data of any kind about learning | Do not fake it. State it |
| Gate A not run | Needs a dataset download, terms acceptance and skill tags written beforehand. Not worth rushing tonight |
| No user feedback | If two or three people aged 13+ will try it now, record what they actually said and report the number. No consent shortcuts for minors; otherwise skip |
| Proposal promises separate accuracy for low prior scores; the harness does not do it | List it as planned (see corrections file) |
| Relatedness definition was changed after seeing a result (structure only, no outcome data) | Already disclosed; keep it disclosed |

## Top fixes, in order

1. Commit and push everything that should be public; check the repo signed out.
2. Record the video and add the link.
3. Paste the write-up into Devpost and submit **well before 11:45pm Central**, then edit if time allows.
4. Caption the "under 1%" forecasts, and add the scheduler result to the in-app "How we know" page.
5. If the proposal is attached to the submission, fix it first (see `proposal-corrections.md`) or leave it out.
