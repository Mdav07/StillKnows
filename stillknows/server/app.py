"""HTTP API. See docs/CONTRACTS.md. Run: uvicorn stillknows.server.app:app"""

import dataclasses
import mimetypes
import secrets
import time
from typing import Annotated, Callable

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import (BaseModel, ConfigDict, Field, StrictBool, StringConstraints,
                      model_validator)

from stillknows import model
from stillknows.contracts import Attempt

from . import db as store
from . import insights
from .content import Content, ContentError, load_content, load_relatedness
from .grading import Grade, grade
from .selection import select, shuffled_choices
from .settings import Settings
from .whatif import router as whatif_router

# The Windows registry can map .js to text/plain, which breaks ES module imports.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("text/javascript", ".mjs")

QuestionId = Annotated[str, StringConstraints(min_length=1, max_length=200)]
AnswerText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Unit = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class NewStudent(Body):
    age_13_or_over: StrictBool


class AttemptIn(Body):
    question_id: QuestionId
    answer: AnswerText | None = None
    confidence: Unit | None = None
    jol: Unit | None = None
    dont_know: StrictBool = False
    response_s: Annotated[float, Field(ge=0, le=86400, allow_inf_nan=False)]

    @model_validator(mode="after")
    def answered_or_not(self):
        if self.dont_know:
            if self.answer is not None:
                raise ValueError("send either answer or dont_know, not both")
        elif self.answer is None or self.confidence is None or self.jol is None:
            raise ValueError("answer, confidence and jol are required")
        return self


class HintIn(Body):
    question_id: QuestionId


class Advance(Body):
    days: Annotated[float, Field(gt=0, le=3650, allow_inf_nan=False)]


class Engine:
    """Content, storage and the learner model, held for one app."""

    def __init__(self, settings: Settings, clock: Callable[[], float]):
        self.settings = settings
        self.clock = clock
        self.db = store.Database(settings.db_path)
        self._loaded = None

    def load(self) -> tuple[Content, object]:
        if self._loaded is None:
            try:
                content = load_content(self.settings.content_dir)
            except ContentError as exc:
                raise HTTPException(503, f"content not available: {exc}") from exc
            K = load_relatedness(self.settings.relatedness_path, content.skill_ids)
            self._loaded = (content, K)
        return self._loaded

    def now(self, conn) -> float:
        offset = store.clock_offset(conn) if self.settings.demo else 0.0
        return self.clock() / 86400 + offset

    @property
    def params(self):
        return model.Params(gamma=self.settings.gamma)

    def forecast_state(self, state, states, now):
        """The state with its brain-adjusted half-life (unchanged when gamma is 0)."""
        content, K = self.load()
        if not self.settings.gamma or state.skill_id not in content.skills:
            return state
        half_life = model.brain_half_life(
            state, states, K, content.skill_ids, now, self.params)
        return dataclasses.replace(state, half_life_days=float(half_life))

    def review_time(self, forecast) -> float:
        return float(model.next_review_t(
            forecast, self.params, half_life=forecast.half_life_days))


def create_app(settings: Settings | None = None, *, clock: Callable[[], float] = time.time,
               llm_transport: httpx.BaseTransport | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    engine = Engine(settings, clock)
    app = FastAPI(title="StillKnows")

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError):
        # Contract: {detail: str}. Do not echo the submitted values back.
        detail = "; ".join(
            f"{'.'.join(str(p) for p in e['loc'] if p != 'body') or 'body'}: {e['msg']}"
            for e in exc.errors())
        return JSONResponse({"detail": detail}, status_code=422)

    def student(authorization: Annotated[str | None, Header()] = None) -> str:
        scheme, _, token = (authorization or "").partition(" ")
        if scheme.lower() == "bearer" and token.strip():
            with engine.db.connect() as conn:
                row = conn.execute("SELECT id FROM students WHERE token_hash = ?",
                                   (store.hash_token(token.strip()),)).fetchone()
            if row:
                return row["id"]
        raise HTTPException(401, "missing or invalid token",
                            headers={"WWW-Authenticate": "Bearer"})

    Student = Annotated[str, Depends(student)]

    def served_row(conn, student_id):
        return conn.execute("SELECT * FROM served WHERE student_id = ?", (student_id,)).fetchone()

    @app.post("/api/students")
    def create_student(body: NewStudent):
        if not body.age_13_or_over:
            raise HTTPException(400, "StillKnows is for ages 13 and up")
        student_id = "s_" + secrets.token_hex(12)
        token = secrets.token_urlsafe(32)
        with engine.db.connect(write=True) as conn:
            conn.execute("INSERT INTO students VALUES (?, ?, ?)",
                         (student_id, store.hash_token(token), engine.now(conn)))
        return {"student_id": student_id, "token": token}

    @app.delete("/api/students/me")
    def delete_student(student_id: Student):
        with engine.db.connect(write=True) as conn:
            conn.execute("DELETE FROM students WHERE id = ?", (student_id,))  # cascades
        return {"deleted": True}

    @app.get("/api/next")
    def next_question(student_id: Student):
        content, _ = engine.load()
        with engine.db.connect(write=True) as conn:
            now = engine.now(conn)
            attempts = store.load_attempts(conn, student_id)
            states = store.load_states(conn, student_id)
            review_times = {
                sid: engine.review_time(engine.forecast_state(s, states, now))
                for sid, s in states.items()}
            pick, wait = select(content, student_id, attempts, review_times, now)
            if pick is None:
                conn.execute("DELETE FROM served WHERE student_id = ?", (student_id,))
                return {"done": True, "next_due_days": wait}
            q = pick.question
            old = served_row(conn, student_id)
            # Refetching an unanswered question keeps it; anything else starts fresh,
            # which also closes any open retry.
            if not (old and old["question_id"] == q["id"] and old["mode"] == pick.mode
                    and old["attempts_made"] == 0):
                conn.execute(
                    "INSERT OR REPLACE INTO served (student_id, question_id, mode, served_t) "
                    "VALUES (?, ?, ?, ?)", (student_id, q["id"], pick.mode, now))
        return {
            "done": False,
            "mode": pick.mode,
            "question": {
                "id": q["id"],
                "skill_id": q["skill_id"],
                "skill_name": content.skills[q["skill_id"]]["name"],
                "kind": q["kind"],
                "prompt": q["prompt"],
                "choices": shuffled_choices(student_id, q),
                "brain": brain_items(content, content.skills[q["skill_id"]]),
            },
        }

    def retry_open(row) -> bool:
        return (row["mode"] == "practice" and row["attempts_made"] == 1
                and row["first_correct"] is not None and row["first_correct"] < 1)

    def open_question(conn, student_id, question_id):
        row = served_row(conn, student_id)
        if (row is None or row["question_id"] != question_id
                or not (row["attempts_made"] == 0 or retry_open(row))):
            raise HTTPException(409, "this question is not awaiting an answer")
        return row

    def hint_limit(conn, student_id, question) -> int:
        """Hints fade: one fewer for each earlier unaided success, but at least one."""
        hints = question.get("hints") or []
        successes = conn.execute(
            "SELECT COUNT(*) FROM attempts WHERE student_id = ? AND skill_id = ? "
            "AND question_id != ? AND assisted = 0 AND correct >= 1",
            (student_id, question["skill_id"], question["id"])).fetchone()[0]
        return max(min(1, len(hints)), len(hints) - successes)

    @app.post("/api/attempts")
    def submit_attempt(body: AttemptIn, student_id: Student):
        content, _ = engine.load()
        q = content.questions.get(body.question_id)
        if q is None:
            raise HTTPException(404, "unknown question")
        with engine.db.connect() as conn:
            before = dict(open_question(conn, student_id, body.question_id))
        if body.dont_know:
            # Nothing to grade: no score, no confidence and no misconception. The empty
            # stored answer marks it (real answers are never empty).
            result = Grade(0.0, None, "choice" if q["kind"] == "mc" else "keywords")
            answer, confidence, jol = "", 0.0, 0.0
        else:
            answer, confidence, jol = body.answer, body.confidence, body.jol
            if q["kind"] == "mc" and answer not in {c["id"] for c in q["choices"]}:
                raise HTTPException(422, "answer must be one of the choice ids")
            # Graded outside the transaction so a slow model call never holds the write lock.
            result = grade(q, answer, use_llm=settings.llm_grader,
                           api_key=settings.api_key, transport=llm_transport)
        correct = result.correct
        with engine.db.connect(write=True) as conn:
            row = served_row(conn, student_id)
            if row is None or dict(row) != before:
                raise HTTPException(409, "this question is not awaiting an answer")
            mode = row["mode"]
            in_check = mode != "practice"
            assisted = row["attempts_made"] > 0 or row["hints_used"] > 0
            now = engine.now(conn)
            misconception = result.misconception
            if misconception not in content.misconceptions:
                misconception = None
            states = store.load_states(conn, student_id)
            previous = states.get(q["skill_id"])
            before_h = None if previous is None else float(
                engine.forecast_state(previous, states, now).half_life_days)
            state = model.update(previous, Attempt(
                skill_id=q["skill_id"], question_id=q["id"], t_days=now, correct=correct,
                confidence=confidence, jol=jol, response_s=body.response_s,
                assisted=assisted, mode=mode), engine.params)
            if misconception and misconception not in state.misconceptions:
                state.misconceptions = [*state.misconceptions, misconception]
            store.save_state(conn, student_id, state)
            states[state.skill_id] = state
            conn.execute(
                "INSERT INTO attempts (student_id, question_id, skill_id, mode, t_days, answer, "
                "correct, confidence, jol, response_s, assisted, misconception, grader) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (student_id, q["id"], q["skill_id"], mode, now, answer, correct,
                 confidence, jol, body.response_s, int(assisted), misconception,
                 result.grader))
            conn.execute(
                "UPDATE served SET attempts_made = attempts_made + 1, "
                "first_correct = COALESCE(first_correct, ?) WHERE student_id = ?",
                (correct, student_id))
            can_hint = (retry_open(served_row(conn, student_id))
                        and row["hints_used"] < hint_limit(conn, student_id, q))
            forecast = engine.forecast_state(state, states, now)
            next_review = max(0.0, engine.review_time(forecast) - now)
        return {
            "correct": correct,
            "explanation": None if in_check else q.get("explanation"),
            "misconception": None if in_check or correct >= 1
                             else content.misconception(misconception),
            "can_hint": can_hint,
            "next_review_days": next_review,
            "half_life_days": float(forecast.half_life_days),
            "half_life_before_days": before_h,
            "grader": result.grader,
        }

    @app.post("/api/hint")
    def hint(body: HintIn, student_id: Student):
        content, _ = engine.load()
        with engine.db.connect(write=True) as conn:
            row = served_row(conn, student_id)
            if row is not None and row["mode"] != "practice":
                raise HTTPException(409, "no hints during a check")
            if row is None or row["question_id"] != body.question_id or row["attempts_made"] == 0:
                raise HTTPException(409, "hints come only after an attempt")
            q = content.questions.get(body.question_id)
            if q is None or not retry_open(row):
                raise HTTPException(409, "no retry is open for this question")
            limit = hint_limit(conn, student_id, q)
            used = row["hints_used"]
            if used >= limit:
                raise HTTPException(409, "no hints left")
            conn.execute("UPDATE served SET hints_used = hints_used + 1 WHERE student_id = ?",
                         (student_id,))
        return {"hint": q["hints"][used], "remaining": limit - used - 1}

    @app.get("/api/dashboard")
    def dashboard(student_id: Student):
        content, K = engine.load()
        with engine.db.connect() as conn:
            now = engine.now(conn)
            states = store.load_states(conn, student_id)
            attempts = store.load_attempts(conn, student_id)
            served = served_row(conn, student_id)
        # The confrontation text is help, so it is withheld while a check question is open.
        check_open = (served is not None and served["mode"] != "practice"
                      and served["attempts_made"] == 0)
        skills, brain, seen = [], [], set()
        for skill_id, skill in content.skills.items():
            state = states.get(skill_id)
            if state is None:
                continue
            forecast = engine.forecast_state(state, states, now)
            skills.append({
                "id": skill_id,
                "name": skill["name"],
                "half_life_days": float(forecast.half_life_days),
                "recall_now": float(model.recall(forecast, now)),
                "recall_7": float(model.recall(forecast, now + 7)),
                "recall_28": float(model.recall(forecast, now + 28)),
                "next_review_days": max(0.0, engine.review_time(forecast) - now),
                "processes": [content.processes[p]["name"]
                              for p in skill.get("processes", []) if p in content.processes],
            })
            for item in brain_items(content, skill):
                key = (item["region_id"], item["process"])
                if key not in seen:
                    seen.add(key)
                    brain.append(item)
        open_mix_ups = [] if check_open else unresolved_misconceptions(content, attempts)
        mix_up_for = {m["skill_name"]: m["name"] for m in reversed(open_mix_ups)}
        for row in skills:
            row["action"] = insights.skill_action(
                row, [a for a in attempts if a["skill_id"] == row["id"]],
                mix_up_for.get(row["name"]))
        return {
            "skills": skills,
            "next_steps": insights.next_steps(skills),
            "confidence": insights.confidence_note(attempts),
            "calibration": calibration(attempts),
            "misconceptions": open_mix_ups,
            "brain": brain,
            "brain_in_forecast": bool(settings.gamma and K.any()),
        }

    @app.get("/api/simulation/maya_dev")
    def simulation_maya_dev():
        return maya_dev_payload()

    app.include_router(whatif_router)

    @app.get("/api/config")
    def config():
        return {"demo": settings.demo}

    @app.post("/api/demo/advance")
    def demo_advance(body: Advance):
        if not settings.demo:
            raise HTTPException(404, "demo mode is off")
        with engine.db.connect(write=True) as conn:
            total = store.advance_clock(conn, body.days)
        return {"offset_days": total}

    # Mounted last so that /api routes win. Only web/ is served: content stays private.
    for route, directory in (("/brain", settings.web_dir / "brain"),
                             ("/", settings.web_dir / "app")):
        if directory.is_dir():
            app.mount(route, StaticFiles(directory=directory, html=True))
    return app


SUBCORTEX = {"accumb": "accumbens", "amyg": "amygdala", "caud": "caudate",
             "hippo": "hippocampus", "pal": "pallidum", "put": "putamen", "thal": "thalamus"}


def brain_items(content, skill) -> list[dict]:
    """The regions group studies link to the kinds of thinking a skill uses."""
    items = []
    for process_id in skill.get("processes", []):
        process = content.processes.get(process_id)
        if process is None:
            continue
        evidence = (process.get("evidence") or [{}])[0]
        items.extend({
            "region_id": region,
            "label": region_label(region),
            "process": process["name"],
            "evidence_url": evidence.get("url"),
            "strength": evidence.get("strength"),
        } for region in process.get("regions", []))
    return items


def region_label(region_id: str) -> str:
    """'L_precuneus' or 'Lhippo' -> 'Left precuneus', 'Left hippocampus'."""
    side = {"L": "Left", "R": "Right"}.get(region_id[:1])
    if side is None:
        return region_id
    name = region_id[1:].lstrip("_")
    return f"{side} {SUBCORTEX.get(name, name)}"


def schedule_text(times) -> str:
    """Describe a simulated schedule from the answer times the model actually used."""
    gaps = [b - a for a, b in zip(times, times[1:])]
    if times[-1] - times[0] < 1:
        return (f"{len(times)} correct answers in one evening, "
                f"{round(gaps[0] * 1440)} minutes apart")
    days = ", ".join(f"{g:g}" for g in gaps)
    return f"{len(times)} correct answers spread out, at gaps of {days} days"


def maya_dev_payload(delay_days: float = 7.0) -> dict:
    """SIMULATION computed from the model on each request; no student data."""
    results = model.maya_dev(later_days=delay_days)
    return {
        "label": model.LABEL,
        "delay_days": delay_days,
        "students": [
            {"name": name, "schedule": schedule_text(times),
             "half_life_days": float(results[key].half_life_days),
             "recall": float(results[key].recall_later)}
            for key, name, times in (("maya", "Maya", model.EVENING_FIVE),
                                     ("dev", "Dev", model.SPACED_GAPS))
        ],
    }


def unresolved_misconceptions(content: Content, attempts: list) -> list[dict]:
    """Misconceptions shown in practice and not yet put right, most frequent first.

    Check attempts are ignored entirely, so nothing here hints at a check result.
    One is put right when the student later answers, unaided and fully correctly, a
    practice question that tests for it.
    """
    count: dict[str, int] = {}
    skill_of: dict[str, str] = {}
    for a in attempts:                       # oldest first
        if a["mode"] != "practice":
            continue
        mid = a["misconception"]
        if a["correct"] < 1:
            if mid in content.misconceptions:
                count[mid] = count.get(mid, 0) + 1
                skill_of[mid] = a["skill_id"]
        elif not a["assisted"]:
            question = content.questions.get(a["question_id"])
            for tag in tested_misconceptions(question) if question else ():
                count.pop(tag, None)
    out = []
    for mid, n in sorted(count.items(), key=lambda item: (-item[1], item[0])):
        skill = content.skills.get(skill_of[mid])
        out.append({**content.misconception(mid), "count": n,
                    "skill_name": skill["name"] if skill else skill_of[mid]})
    return out


def tested_misconceptions(question: dict) -> set[str]:
    """The misconceptions a question is able to detect."""
    tagged = question.get("choices") or (question.get("keywords") or {}).get("wrong") or []
    return {t["misconception"] for t in tagged if t.get("misconception")}


def calibration(attempts: list) -> list[dict]:
    """How sure the student said they were against how often they were right (unaided only)."""
    bins: list[list] = [[] for _ in range(5)]
    for a in attempts:
        if not a["assisted"] and a["answer"] != "":  # "don't know" states no confidence
            bins[min(4, int(a["confidence"] * 5 + 1e-9))].append(a)
    return [
        {"said_low": i / 5, "said_high": (i + 1) / 5,
         "said_mean": sum(a["confidence"] for a in rows) / len(rows),
         "right_rate": sum(a["correct"] for a in rows) / len(rows),
         "n": len(rows)}
        for i, rows in enumerate(bins) if rows
    ]


app = create_app()
