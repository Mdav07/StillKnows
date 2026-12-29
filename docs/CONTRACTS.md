# Contracts

Python 3.11. Run with `.venv/Scripts/python`. Shared types: `stillknows/contracts.py`.

## Content (`content/`, JSON)
- `processes.json`: `[{id, name, regions:[region_id], evidence:[{note, url, strength:"strong"|"mixed"|"contested"}]}]` (10+ processes)
- `skills.json`: `[{id, name, processes:[process_id]}]`
- `misconceptions.json`: `[{id, name, confrontation}]`
- `questions.json`: `[{id, skill_id, kind:"mc"|"written", prompt, choices:[{id,text,misconception:id|null}] (mc), answer: choice id (mc) | model answer (written), rubric:[str] (written), keywords:{required:[[synonyms]], wrong:[{any:[str], misconception:id}]} (written), explanation, hints:[str,str], holdout:bool, difficulty:1..3}]`
  `holdout` questions are never used in practice; only in 7 and 28 day checks.

## Region ids
ENIGMA Toolbox labels. Cortex (68, Desikan-Killiany): `L_bankssts` ... `R_insula`. Subcortex (14): `Laccumb, Lamyg, Lcaud, Lhippo, Lpal, Lput, Lthal` and `R...`.

## `stillknows.model` (pure functions, no I/O)
- `Params` dataclass with defaults; `gamma: float = 0.0` (brain nudge off by default)
- `update(state: SkillState | None, attempt: Attempt, params=Params()) -> SkillState`
- `recall(state, t_days) -> float`            # 2 ** (-delta / half_life)
- `brain_half_life(state, states: dict[str, SkillState], K, skill_ids: list[str], t_days, params) -> float`
  `log2 h_i' = log2 h_i + gamma * sum_{j != i} K[i][j] * e_j`, e_j = decayed recent practice on j
- `next_review_t(state, params, target=TARGET_RECALL, half_life=None) -> float`

## `stillknows.brain`
- `load_connectome(n_regions=82) -> (W: np.ndarray, region_ids: list[str])`  (68 also supported)
- `relatedness(skill_ids, skill_processes: dict, process_regions: dict, W, region_ids, alpha=..., beta=...) -> np.ndarray` (diag 0, values in 0..1)
- `scramble(W, rng, lengths: np.ndarray | None = None) -> np.ndarray` (degree preserving; with lengths, also similar link lengths)
- CLI `python -m stillknows.brain.build` writes `data/brain/relatedness.json` = `{skill_ids:[...], matrix:[[...]], meta:{...}}` from `content/`.

## Brain viewer (`web/brain/viewer.js`, served at `/brain/`)
`export async function createBrainViewer(container, {assetsBase="/brain/assets/"}={})` returns
`{ highlight(items /* [{region_id,label,evidence_url,strength}] */), dispose() }`.
three.js via ES module import (vendored or pinned CDN with import inside viewer.js; no import map needed by the page). Regions not in the assets are ignored.

## HTTP API (`stillknows.server`, app object `stillknows.server.app:app`)
Auth: `Authorization: Bearer <token>`. JSON. Errors: `{detail: str}`.
- `POST /api/students {age_13_or_over: true}` -> `{student_id, token}` (400 if false)
- `DELETE /api/students/me` -> `{deleted: true}`
- `GET /api/next` -> `{done:false, mode:"practice"|"check7"|"check28", question:{id,skill_id,skill_name,kind,prompt,choices:[{id,text}]}}` or `{done:true, next_due_days: float|null}`
- `POST /api/attempts {question_id, answer, confidence, jol, response_s}` -> `{correct: float, explanation: str|null, misconception: {id,name,confrontation}|null, can_hint: bool, next_review_days: float, half_life_days: float, half_life_before_days: float|null, grader: "choice"|"keywords"|"llm"}`
  `half_life_before_days` is the skill's half-life before this answer, null on the skill's first answer.
  In check modes: `explanation`, `misconception` are null and `can_hint` is false (all help off).
- `POST /api/attempts {question_id, dont_know: true, response_s}` -> same response. Scored 0 with confidence 0 and no misconception; schedules an early recheck (after 10 minutes or two other answers). In practice the explanation is returned and the usual hint and retry apply; in checks nothing is revealed. `answer` must be absent (422); `confidence` and `jol` are ignored. Left out of `calibration`. `grader` is the question kind's usual value, although nothing is graded.
- `POST /api/hint {question_id}` -> `{hint, remaining}`; 409 before an attempt or during a check. After a wrong practice answer the same question may be retried once; the retry is `assisted`.
- `GET /api/dashboard` -> `{skills:[{id,name,half_life_days,recall_now,recall_7,recall_28,next_review_days}], calibration:[{said_low,said_high,said_mean,right_rate,n}], brain:[{region_id,label,process,evidence_url,strength}], brain_in_forecast: bool, misconceptions:[{id,name,confrontation,skill_name,count}]}`
  Unpractised skills are omitted. `brain` lists regions for the skills practised.
  `misconceptions`: unresolved ones from practice answers only, sorted by `count` (most first). One is resolved when the student later answers, unaided and fully correctly, a practice question that tests for it. Check answers neither add nor resolve. The list is empty while a check question is served and unanswered.
- `GET /api/simulation/maya_dev` (no auth) -> `{label, delay_days, students:[{name, schedule, half_life_days, recall}]}`, computed on each request from `stillknows.model.maya_dev()`. `recall` is the forecast `delay_days` after that student's last answer. It is a SIMULATION, not student data: show `label` with it.
- `GET /api/simulation/whatif?days=0,1,3,7,14&per_day=1` (no auth) -> `{label, plan, crammed}`. SIMULATION for the what-if explorer (`#whatif` in the app; `stillknows/server/whatif.py`), not student data: show `label` with it. A made-up learner gives `per_day` (1..5, default 1) correct answers, 5 minutes apart, on each listed day (distinct whole days 0..14, at least one; anything else is 422). `plan` and `crammed` (as many answers, all on day 0) are each `{days, per_day, answers, half_life_days, recall_7, recall_28, curve:[{t,recall}]}`; `recall_7`, `recall_28` and `t` (0..28 in half days) count from that plan's own last answer. Computed on each request with `stillknows.model` default `Params`; nothing is stored.
- `GET /api/config` -> `{demo: bool}`; when env `STILLKNOWS_DEMO=1`, `POST /api/demo/advance {days}` shifts the clock.
- Static: `web/app/` at `/`, `web/brain/` at `/brain/`.
Database path: env `STILLKNOWS_DB` (default `stillknows.db`). Gamma: env `STILLKNOWS_GAMMA` (default 0).

## Running
`run_demo.ps1` / `run_demo.sh [port]` create `.venv` if missing, install requirements and start in demo mode. `python -m stillknows.server [--host H] [--port P]` starts the server alone.

## Keyword grader
Matching ignores case, apostrophes and unit spellings (`12km/s`, `twelve kilometres per second`), and a required phrase directly negated ("not the same speed") does not count. `python scripts/eval_grader.py` scores it on `tests/data/paraphrases_{dev,holdout}.json` (AI-written, NOT student data; dev was used for tuning, holdout was not).

## Rules
Edit only your task's folders. Never report a result you did not run. Label simulated data as simulated. Keep licences and attributions. Do not commit or push.

Brain-centred pages: `GET /api/next` returns `question.brain` (the same items as `dashboard.brain`, for that question's skill), and each `dashboard.skills` entry has `processes` (names).

Action-first insights (`stillknows/server/insights.py`): `GET /api/dashboard` also returns `skills[].action = {kind: fix|review_now|wait, do, why, because, answers, right, sittings}`, `next_steps = [{skill_id, skill_name, kind, do, why}]` (at most 3, most urgent first) and `confidence = {kind: over|under|matched|too_few, text, answers, said?, right?}`. All text is plain sentences restating model estimates or counts of the student's own answers.
