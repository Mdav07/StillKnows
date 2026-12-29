# Gate A: does the model predict later answers, and does the wiring help?

**Status: Gate A has NOT been run on real data.** Only synthetic data (in
`tests/gates/`) have gone through this harness. No dataset has been downloaded.

## Run

```
.venv/Scripts/python -m stillknows.gates --format assistments2012 --data <file.csv> \
    --data-label "ASSISTments 2012-13 (public log)" \
    --skills <assistments_skills.json> --out reports/gate_a_assistments

.venv/Scripts/python -m stillknows.gates --format ednet --data <KT1 folder> \
    --questions <contents/questions.csv> --max-students 20000 \
    --data-label "EdNet KT1 (public log, 20000-student subsample)" \
    --skills <ednet_skills.json> --out reports/gate_a_ednet
```

`--format generic` reads columns `student, skill, correct, timestamp,
response_time` (timestamp: Unix seconds or ISO date-time; response time in
seconds). Without `--skills`, only the learner model is judged.

## Before a real run

1. **Tag the dataset's skills.** `--skills` has the shape of
   `content/skills.json` (`[{id, name, processes:[...]}]`), with `id` equal to
   the dataset's `skill_id` (ASSISTments) or tag number (EdNet). The app's
   physics skills do not apply. Write the tags before looking at outcomes.
   Untagged skills are still scored, but give and receive no nudge.
2. Confirm the choices below that the proposal does not settle.

## What is compared

All on the same held-out attempts (students split 80/20; everything is fitted on
training students only). Lower log loss wins; predictions are clipped to
[0.01, 0.99] as in `stillknows.model.fit`.

- Logistic baseline: earlier right and wrong answers on the skill, days since
  last practice, and the skill's training success rate.
- Learner model without wiring: five parameters fitted with gamma = 0.
- Real wiring and 1,000 scrambled wirings: same parameters; only relatedness
  changes, and each wiring gets its own gamma fitted on training students.

Rule: keep the learner model only if it beats the baseline; keep the wiring only
if it beats no wiring and at least 95% of scrambles. Bootstrap intervals are
reported for information and do not enter the rule.

## Choices made here (not in the proposal)

- **Untestable:** median Pearson correlation between real and scrambled
  off-diagonal relatedness of 0.98 or more.
- **Scrambles:** length-matched and degree preserving (`--scramble degree` for
  the looser control).
- **Scored attempts:** only those with an earlier attempt on the same skill.
- Confidence is fixed at 0.5 and no attempt counts as assisted (logs hold no
  confidence rating).

## Things to know when reading a result

- The model forecasts recall 2^(-delta/h), so a repeat seconds after practice is
  forecast at about 0.99. Practice logs hold many such repeats, where the true
  success rate is much lower. The baseline has no such limit.
- The five learner parameters are fitted with gamma = 0 and then held fixed, so
  they absorb part of any real effect: the fitted gamma comes out too small (in
  synthetic tests, about 0.1-0.2 for a planted 0.3). This is conservative.
- Power: in synthetic runs (8 skills, 150 students, 60 attempts each, 40
  scrambles) the wiring was kept in 0 of 20 runs with no planted effect, 6 of 10
  with gamma 0.1 and 10 of 10 with gamma 0.3. These say nothing about power on
  real logs.
- The baseline knows how hard each skill is; the learner model does not.
- EdNet answers in one question bundle share a timestamp.

## Getting the data

Read and accept each publisher's terms first. Keep the files out of git.

**ASSISTments 2012-13 with affect**
<https://sites.google.com/site/assistmentsdata/datasets/2012-13-school-data-with-affect>
(Google Drive link on that page; the page warns the unzipped file is large).
Columns used: `user_id`, `skill_id`, `start_time`, `correct`,
`ms_first_response` (ms), `original` (only `1`, main problems, is kept).

**EdNet KT1 and contents** <https://github.com/riiid/ednet> (CC BY-NC 4.0).
`KT1/u<id>.csv`: `timestamp` (ms), `question_id`, `user_answer`,
`elapsed_time` (ms). `contents/questions.csv`: `question_id`, `correct_answer`,
`tags` (`;`-separated; only the first tag is used here).

**Not verified:** both layouts come from those pages (checked 2026-12-28 through
an automated summary), not from the files. In particular the `start_time` text
format and the ASSISTments file name are unverified, and the EdNet page is
inconsistent about its KT1 columns (`solving_id` or `bundle_id`; neither is
used). The proposal's "29,018 learners after filtering" filter is not
reproduced, because its definition is not recorded here.

## Scale

State replay is vectorized; each wiring reuses one sparse table of recent
practice (one entry per scored attempt per other skill the student has
practised). On a SYNTHETIC log of 200,000 rows and 100 skills on this laptop,
100 scrambles took about 22 s after fitting. By extrapolation only, 1,000 on
ASSISTments would take under an hour; this has not been measured.
Length-matched scrambles also take about 0.5 s each to generate. All of EdNet (784,309 students) will not fit in memory: use
`--max-students`, and report that you did.
