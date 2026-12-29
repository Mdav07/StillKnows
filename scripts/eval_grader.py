"""Accuracy of the keyword grader on labelled paraphrases.

The answers were written by AI agents for this test. They are NOT student data, and
the figures say nothing about accuracy on real student answers.

Usage: python scripts/eval_grader.py [--show dev|holdout]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from stillknows.server.grading import grade_keywords  # noqa: E402

SETS = {name: ROOT / "tests" / "data" / f"paraphrases_{name}.json" for name in ("dev", "holdout")}


def evaluate(path: Path, questions: dict) -> tuple[dict, list]:
    """Counts, and the misgraded answers. Right = full credit for a correct answer,
    less than full credit for a wrong one."""
    answers = json.loads(path.read_text(encoding="utf-8"))["answers"]
    n = {"correct": 0, "correct_full": 0, "wrong": 0, "wrong_not_full": 0, "wrong_below_half": 0}
    errors = []
    for qid, groups in answers.items():
        for label in ("correct", "wrong"):
            for text in groups[label]:
                score = grade_keywords(questions[qid], text).correct
                n[label] += 1
                if label == "correct":
                    n["correct_full"] += score >= 1
                else:
                    n["wrong_not_full"] += score < 1
                    n["wrong_below_half"] += score < 0.5
                if (score >= 1) != (label == "correct"):
                    errors.append((qid, label, score, text))
    return n, errors


def load_questions(path: Path = ROOT / "content" / "questions.json") -> dict:
    return {q["id"]: q for q in json.loads(path.read_text(encoding="utf-8"))}


def report(name: str, n: dict) -> str:
    right, total = n["correct_full"] + n["wrong_not_full"], n["correct"] + n["wrong"]
    return (f"{name:8} accuracy {right}/{total} = {right / total:.1%} | correct given full "
            f"credit {n['correct_full']}/{n['correct']} | wrong denied full credit "
            f"{n['wrong_not_full']}/{n['wrong']} | wrong scored under 0.5 "
            f"{n['wrong_below_half']}/{n['wrong']}")


if __name__ == "__main__":
    questions = load_questions()
    show = sys.argv[2] if sys.argv[1:2] == ["--show"] else None
    for name, path in SETS.items():
        n, errors = evaluate(path, questions)
        print(report(name, n))
        if name == show:
            for e in errors:
                print("  ", *e)
