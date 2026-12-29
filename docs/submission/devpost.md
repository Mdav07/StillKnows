# Devpost write-up (ready to paste)

**Project name:** StillKnows

**Elevator pitch:** Same quiz score, different memory next week. StillKnows forecasts what you will still know, times your practice to change it, and checks you with all help off.

**Try it:** https://github.com/rajarshi51382/StillKnows (runs locally; setup in the README)

**Built with:** python, fastapi, sqlite, numpy, scipy, javascript, three.js, claude-code

Paste everything below this line into "About the project".

---

## The problem

Maya crams on Thursday night. Dev spreads the same practice over two weeks. Both can walk into Friday's quiz and get the same score. The gradebook cannot tell them apart, and often neither can they.

Schools mostly record whether an answer was right **today**. They rarely record whether it will still be right in a month, without help.

- **Grades rose while scores slipped.** Average US high school GPA went from 3.00 (2009) to 3.11 (2019), while twelfth-grade math scores fell for students in mid-level and rigorous courses ([NAGB 2022](https://www.nagb.gov/content/dam/nagb/en/documents/newsroom/press-releases/2022/20220311_NAGB_HSTSpressrelease_vF.pdf)).
- **Today's score can point the wrong way.** Students who restudied a passage beat self-testers after five minutes (83% vs 71%). A week later they lost (40% vs 61%), though they had expected to remember more ([Roediger & Karpicke 2006](https://doi.org/10.1111/j.1467-9280.2006.01693.x)).
- **Help can hide the gap.** An unguarded AI tutor raised high school students' practice scores by 48%. With it removed, they scored 17% lower than students who never had it ([Bastani et al. 2025](https://doi.org/10.1073/pnas.2422633122)).

If students cannot feel the difference between "I got it right" and "I will still know it", they stop practising too early. That is the problem we are working on.

## Inspiration

We started with a tempting question: could a tutor watch your brain rewire as you learn? The research we read said no, not from a browser and not in one sitting. It suggested better questions. Which *wrong* idea does a student hold? What will they still know next month? And can the brain's average wiring tell us which skills help each other last, or is that just a pretty picture?

## What it does

StillKnows is a prototype tutor for force and motion, a topic whose misconceptions are well studied. It is for ages 13 and up.

1. **Answer alone.** No hints until you have tried. You also say how sure you are. "I don't know yet" is a valid answer.
2. **Name the wrong idea.** A wrong answer is matched to a likely misconception (for example, "moving things carry a force that keeps them going") and answered directly. Hints come one at a time and become fewer as you succeed.
3. **Forecast.** Each skill gets a memory half-life: the days until your chance of recalling it falls to 50%. It uses correctness, confidence, response time and time since practice.
4. **Schedule.** The next review is set for when forecast recall reaches about 70%. It does not yet take a quiz date into account.
5. **Check with help off.** At 7 and 28 days you get held-back questions, with no hints and no explanations.
6. **Reveal.** You see your forecast, how sure you felt against how often you were right, what is tripping you up, and a 3D average human brain showing networks linked to the thinking your questions use. It is not your brain, and the screen says so.

The first screen shows the Maya and Dev idea as a labelled **simulation**: five correct answers in one evening give a 4% forecast of recall a week later; five correct answers spread over two weeks give 82%. Those numbers come from our model with hand-set settings, comparing two schedules we picked by hand. They are not student results, and not a test of our scheduler (that is below, and it is less flattering).

## How we built it

- **Learner model:** a small half-life forgetting curve, p = 2^(−days / half-life), a teacher could read. It builds on half-life regression ([Settles & Meeder 2016](https://doi.org/10.18653/v1/P16-1174)). Its settings are not yet fitted to data.
- **Content:** 8 skills, 48 questions (half written-answer, one third held back for checks), 22 misconceptions, and 13 mental processes linked to brain regions, each with a cited study rated strong, mixed or contested.
- **App:** FastAPI and SQLite on the back, plain JavaScript on the front, no build step. Multiple choice and keyword grading work offline. An optional language-model grader is off by default.
- **Brain:** group-average data from the ENIGMA Toolbox (82 regions, 1,190 connections) and 9,999 fibre paths sampled from the HCP1065 atlas, drawn with three.js.
- **AI assistance:** Claude (Anthropic), including Claude Code agents, searched the literature, drafted the proposal, and wrote much of the code and learning content.

## The part we are most careful about: testing our own big idea

It is easy to put a glowing brain in an education app. Research suggests irrelevant neuroscience makes explanations more satisfying to non-experts ([Weisberg et al. 2008](https://doi.org/10.1162/jocn.2008.20040)). So the brain has to earn its place, and by default it changes **nothing**: not your forecast, not your questions.

**Check 1: does the wiring carry real information?** We spread a signal along the real connectome and asked how well it matches which regions are active together at rest, against 800 scrambled wirings. Scores are rank correlations (1 is perfect).

| Regions | Real wiring | Scrambled, same links per region (mean / best) | Scrambled, similar lengths too (mean / best) |
| --- | --- | --- | --- |
| 68 | 0.340 | 0.134 / 0.173 | 0.296 / 0.330 |
| 82 | 0.178 | −0.038 / −0.002 | 0.099 / 0.132 |

With settings fixed before scoring, real wiring beat all 800 scrambles of both kinds. Two cautions: with stricter length matching, tried afterwards, 78 of 800 scrambles on 68 regions did at least as well; and this says nothing about learning.

**Check 2: can our skill tags even feel the wiring?** At first, no. Scores for how related two skills are came out almost identical with real and scrambled wiring (correlation about 0.999), because skills shared so many brain regions that the wiring hardly mattered. Any "brain-powered" gain would have been an illusion. We changed the definition to compare only the regions two skills do **not** share; the correlation with scrambled wiring fell to 0.05 (same links per region) and 0.60 (similar lengths too). We made this change using brain structure alone, before any learning data.

## Stress-testing the scheduler: it mostly loses on a quiz date

We simulated 500 students, 6 skills each, with the same five practices per skill under four schedules over 14 days: cramming on day 14, evenly spaced, expanding gaps, and our 70% rule. Most simulated learners deliberately forget or learn differently from our model. **This is simulation only, not evidence about students.**

- **One day after the quiz,** our scheduler trailed the best alternative in all 8 learner types, by 22 to 65 points.
- **Seven days after,** cramming scored higher in 6 of 8 and tied in one. The better fixed schedule beat ours in 6 of 8.
- **28 days after,** it came out ahead only for the two power-law learners, by about 1 point or less, which is too small to matter.

The likely reason: the rule ignores the quiz date, and typically uses up its practices in the first three days while the other schedules are still practising on day 14. Timed from each schedule's own last practice it does better, though not for every learner. We then tried the obvious fix, still in simulation: hold one of the five practices back for quiz day, a rule we fixed before running it. It beat our current scheduler for all 8 learner types one day after the quiz and 7 of 8 a week after, but still usually trailed the best simple schedule. **The app does not do this yet.** Full tables: [docs/EVALUATION.md](https://github.com/rajarshi51382/StillKnows/blob/master/docs/EVALUATION.md).

## Challenges

- **Our own idea failed its first structural check** (above). We reported it and changed the method, which also made the relatedness values much smaller.
- **Numbers that did not reproduce.** Our early proposal reported 0.437 and 0.196 for the wiring check. A fresh implementation with settings fixed in advance got 0.340 and 0.178. A different setting, found after seeing results, reproduces the old figures. We report the new ones.
- **Our scheduler lost our own simulation** on quiz-date tests (above).
- **Grading written physics answers without sending them anywhere.** Keyword matching is private and works offline but can miss things. On 120 held-out test answers written by AI agents (not students), it agreed with the intended grade on 91.7%, up from 86.7%.
- **Not overclaiming.** A simulation is not a study. Passing software tests is not learning.

## What we are proud of

- A working loop: answer, misconception feedback, forecast, review schedule, help-off checks.
- A brain view that states on screen what it is and is not, with evidence strength for every lit region and a plain chart beside it.
- A test harness that can remove our most eye-catching feature.

## What we learned

A right answer is weak evidence of lasting learning. And an impressive visual is not evidence at all until something could prove it useless.

## What's next

No student has used StillKnows in a study, and we have no evidence yet that it improves learning. Three gates, each with a stopping rule:

| Gate | Question | Rule | Status |
| --- | --- | --- | --- |
| A. Forecast | Does the model predict later answers in public practice logs, and does the wiring help? | Keep the model only if it beats a simple logistic baseline; keep the wiring only if it beats no wiring and 95% of scrambles | Harness built, run on synthetic data only. **Not run on real data** |
| B. Brain | Does our memory map match brain activity on exam questions? (exploratory) | Drop the map if it does no better than without wiring, or than 95% of scrambles | **Not run** |
| C. Students | After 28 days, help off, can students solve new problems better than with fixed spacing? | Randomized trial, 188 enrolled so 75 per group finish | **Not run** |

First, though, the scheduler needs to know the quiz date. Reserving one practice helped in simulation but was not enough to beat simple schedules, so that needs more work. Before any student trial: physics teacher review of the content, ethics approval and parental consent, and a 40-student pilot. If the wiring loses Gate A, it comes out, and we publish that.

*Data: ENIGMA Toolbox (BSD-3). HCP1065 atlas, Yeh 2022 (CC BY-SA 4.0). Data were provided in part by the Human Connectome Project, WU-Minn Consortium.*
