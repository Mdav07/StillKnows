"""Plain-language next steps from a forecast: what to do, when, and why.

Pure functions over numbers the dashboard already has. Every sentence restates a
model estimate or a count of the student's own answers; none is a measurement.
"""
from __future__ import annotations

SITTING_GAP_DAYS = 0.5   # answers closer together than this count as one sitting
CONFIDENCE_MIN_ANSWERS = 5
CONFIDENCE_GAP = 0.15


def _days(d: float) -> str:
    if d < 1:
        return "less than a day"
    n = round(d, 1) if d < 10 else round(d)
    n = int(n) if float(n).is_integer() else n
    return "1 day" if n == 1 else f"{n} days"


def _pct(x: float) -> str:
    p = min(1.0, max(0.0, x)) * 100
    return "under 1%" if 0 < p < 0.5 else f"{round(p)}%"


def _chance(x: float) -> str:
    """'About 20% chance' or 'Under 1% chance'."""
    p = _pct(x)
    return f"{p.capitalize()} chance" if p.startswith("under") else f"About {p} chance"


def evidence(rows: list) -> dict:
    """Counts of the student's answers on one idea. `rows` are oldest first."""
    sittings, last = 0, None
    for a in rows:
        if last is None or a["t_days"] - last > SITTING_GAP_DAYS:
            sittings += 1
        last = a["t_days"]
    return {"answers": len(rows),
            "right": sum(1 for a in rows if a["correct"] >= 1),
            "sittings": sittings}


def reason(ev: dict) -> str:
    """Why the forecast looks the way it does, from the answers behind it."""
    answers, right, sittings = ev["answers"], ev["right"], ev["sittings"]
    if answers == 0:
        return "No answers yet."
    if answers == 1:
        text = "One answer so far, so this is a rough first estimate."
    elif sittings == 1:
        text = (f"All {answers} answers came in one sitting. "
                "The model expects answers bunched together to fade fast.")
    else:
        text = (f"{answers} answers over {sittings} separate sittings. "
                "The model expects spaced answers to last longer.")
    if right < answers:
        missed = answers - right
        text += f" {missed} of {answers} {'was' if missed == 1 else 'were'} not fully right."
    return text


def skill_action(skill: dict, rows: list, mix_up: str | None = None) -> dict:
    """One instruction for one idea. `mix_up` is an unresolved misconception's name."""
    ev = evidence(rows)
    due = skill["next_review_days"] <= 0
    if mix_up:
        kind, do = "fix", "Retry a question on this today"
        why = f"A wrong answer pointed to a common mix-up: {mix_up}."
    elif due and skill["recall_now"] < 0.5:
        kind, do = "review_now", "Practise this today"
        why = (f"{_chance(skill['recall_now'])} you would recall it right now, "
               "so it has probably slipped.")
    elif due:
        kind, do = "review_now", "Practise this today"
        why = (f"{_chance(skill['recall_now'])} you recall it now. "
               "It is due: the forecast has dropped to the review point.")
    else:
        kind = "wait"
        do = f"Leave this for {_days(skill['next_review_days'])}"
        why = (f"{_chance(skill['recall_now'])} you recall it now. "
               "The next review is set for when that drops to 70%.")
    return {"kind": kind, "do": do, "why": why, "because": reason(ev), **ev}


def next_steps(skills: list[dict], limit: int = 3) -> list[dict]:
    """The few things to do first: mix-ups, then what has slipped most, then what is next."""
    rank = {"fix": 0, "review_now": 1, "wait": 2}
    ordered = sorted(
        skills,
        key=lambda s: (rank[s["action"]["kind"]],
                       s["next_review_days"] if s["action"]["kind"] == "wait" else s["recall_now"]))
    acting = [s for s in ordered if s["action"]["kind"] != "wait"]
    chosen = acting[:limit] or ordered[:1]
    return [{"skill_id": s["id"], "skill_name": s["name"], "kind": s["action"]["kind"],
             "do": s["action"]["do"], "why": s["action"]["why"]} for s in chosen]


def confidence_note(attempts: list) -> dict:
    """Whether the student's sureness matched their results (unaided answers only)."""
    rows = [a for a in attempts if not a["assisted"] and a["answer"] != ""]
    if len(rows) < CONFIDENCE_MIN_ANSWERS:
        return {"kind": "too_few", "answers": len(rows),
                "text": "Not enough answers yet to compare how sure you felt with how you did."}
    said = sum(a["confidence"] for a in rows) / len(rows)
    right = sum(a["correct"] for a in rows) / len(rows)
    numbers = f"On average you said {_pct(said)} sure and scored {_pct(right)}."
    if said - right > CONFIDENCE_GAP:
        kind = "over"
        text = f"{numbers} You felt surer than your results. When you feel sure, check one step before you submit."
    elif right - said > CONFIDENCE_GAP:
        kind = "under"
        text = f"{numbers} You did better than you felt. You can trust your answers a little more."
    else:
        kind, text = "matched", f"{numbers} Your sureness matched your results."
    return {"kind": kind, "answers": len(rows), "said": said, "right": right, "text": text}
