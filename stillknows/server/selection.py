"""Pick the next question: delayed checks, due reviews, early rechecks, then new skills.

Everything here is a pure function of the student's history and the current time.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass

from .content import Content

CHECKS = (("check7", 7.0), ("check28", 28.0))
CONFIDENT = 0.7                      # confidence at or above this counts as "sure"
WRONG = 0.5                          # a score below this counts as wrong
RECHECK_DELAY_DAYS = 10 / 1440       # early recheck after 10 minutes...
RECHECK_AFTER_OTHERS = 2             # ...or after two answers on other skills
MAX_RECHECKS = 2                     # then normal spacing takes over


@dataclass
class Pick:
    question: dict
    mode: str
    reason: str                      # check | review | recheck | new


def _order(student_id: str, item_id: str) -> str:
    return hashlib.sha256(f"{student_id}:{item_id}".encode()).hexdigest()


def _checks(content: Content, student_id: str, attempts: list) -> list[tuple[float, str, dict]]:
    """(due time, mode, holdout question) for each skill's next outstanding check."""
    first: dict[str, float] = {}
    done: set[tuple[str, str]] = set()
    seen: set[str] = set()
    for a in attempts:
        seen.add(a["question_id"])
        if a["mode"] == "practice":
            first.setdefault(a["skill_id"], a["t_days"])
        else:
            done.add((a["skill_id"], a["mode"]))
    out = []
    for skill_id, start in first.items():
        unused = [q for q in content.questions_for(skill_id, holdout=True) if q["id"] not in seen]
        if not unused:
            continue  # never reuse a holdout question
        question = min(unused, key=lambda q: _order(student_id, q["id"]))
        for mode, offset in CHECKS:
            if (skill_id, mode) not in done:
                out.append((start + offset, mode, question))
    return out


def _due_check(checks: list, now: float):
    # A check7 that was never taken lapses once check28 is due.
    lapsed = {q["skill_id"] for due, mode, q in checks if mode == "check28" and due <= now}
    due = [c for c in checks
           if c[0] <= now and not (c[1] == "check7" and c[2]["skill_id"] in lapsed)]
    return min(due, key=lambda c: (c[0], c[2]["skill_id"])) if due else None


def _practice_question(content: Content, skill_id: str, attempts: list) -> dict:
    last = {a["question_id"]: (a["t_days"], a["id"]) for a in attempts}
    return min(content.questions_for(skill_id, holdout=False),
               key=lambda q: (last.get(q["id"], (float("-inf"), 0)),
                              q.get("difficulty", 1), q["id"]))


def _rechecks(attempts: list) -> dict[str, float]:
    """skill_id -> earliest recheck time, for skills last answered wrong with confidence, or "don't know"."""
    out: dict[str, float] = {}
    for skill_id in {a["skill_id"] for a in attempts}:
        streak = []
        for a in reversed(attempts):
            if a["skill_id"] != skill_id or a["assisted"]:
                continue
            # "Don't know" (stored as an empty answer) is also worth an early recheck.
            if not (a["correct"] < WRONG
                    and (a["confidence"] >= CONFIDENT or a["answer"] == "")):
                break
            streak.append(a)
        if not streak or len(streak) > MAX_RECHECKS:
            continue
        miss = streak[0]
        others = sum(1 for a in attempts
                     if a["skill_id"] != skill_id and a["id"] > miss["id"])
        out[skill_id] = (miss["t_days"] if others >= RECHECK_AFTER_OTHERS
                         else miss["t_days"] + RECHECK_DELAY_DAYS)
    return out


def select(content: Content, student_id: str, attempts: list,
           review_times: dict[str, float], now: float) -> tuple[Pick | None, float | None]:
    """Return (pick, None), or (None, days until something is due)."""
    checks = _checks(content, student_id, attempts)
    check = _due_check(checks, now)
    if check:
        return Pick(check[2], check[1], "check"), None

    reviews = {s: t for s, t in review_times.items()
               if s in content.skills and content.questions_for(s, holdout=False)}
    due = sorted((t, s) for s, t in reviews.items() if t <= now)
    if due:
        return Pick(_practice_question(content, due[0][1], attempts), "practice", "review"), None

    rechecks = {s: t for s, t in _rechecks(attempts).items() if s in reviews}
    ready = sorted((t, s) for s, t in rechecks.items() if t <= now)
    if ready:
        return Pick(_practice_question(content, ready[0][1], attempts), "practice", "recheck"), None

    practised = {a["skill_id"] for a in attempts}
    for skill_id in content.skill_ids:
        if skill_id not in practised and content.questions_for(skill_id, holdout=False):
            return Pick(_practice_question(content, skill_id, attempts), "practice", "new"), None

    if rechecks:  # nothing else to do, so do not make the student wait for it
        _, skill_id = min((t, s) for s, t in rechecks.items())
        return Pick(_practice_question(content, skill_id, attempts), "practice", "recheck"), None

    upcoming = list(reviews.values()) + [t for t, _, _ in checks if t > now]
    return None, (max(0.0, min(upcoming) - now) if upcoming else None)


def shuffled_choices(student_id: str, question: dict) -> list[dict]:
    """Stable per-student order, without the misconception tags."""
    if question["kind"] != "mc":
        return []
    choices = sorted(question["choices"],
                     key=lambda c: _order(student_id, f"{question['id']}:{c['id']}"))
    return [{"id": c["id"], "text": c["text"]} for c in choices]
