"""The keyword grader on the real question bank.

The paraphrases in tests/data were written by AI agents. They are not student data.
The dev set was used to tune the keywords, so its score is not evidence of accuracy;
the held-out set was only scored. The floors stop a later edit making either worse.
"""
import importlib.util
from pathlib import Path

import pytest

from stillknows.server.grading import grade_keywords, normalise

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("eval_grader", ROOT / "scripts" / "eval_grader.py")
eval_grader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(eval_grader)
QUESTIONS = eval_grader.load_questions()


def score(question_id, answer):
    return grade_keywords(QUESTIONS[question_id], answer).correct


@pytest.mark.parametrize("name,floor_correct,floor_wrong", [("dev", 72, 48), ("holdout", 63, 47)])
def test_paraphrase_accuracy_does_not_regress(name, floor_correct, floor_wrong):
    n, _ = eval_grader.evaluate(eval_grader.SETS[name], QUESTIONS)
    assert (n["correct"], n["wrong"]) == (72, 48)
    assert n["correct_full"] >= floor_correct and n["wrong_not_full"] >= floor_wrong


def test_every_written_question_is_covered_and_accepts_its_model_answer():
    written = {qid for qid, q in QUESTIONS.items() if q["kind"] == "written"}
    for path in eval_grader.SETS.values():
        import json
        assert set(json.loads(path.read_text(encoding="utf-8"))["answers"]) == written
    assert [qid for qid in written if score(qid, QUESTIONS[qid]["answer"]) < 1] == []


def test_reported_false_negative_is_fixed():
    assert score("inertia_2", "It carries on at 12 km/s in a straight line forever since "
                              "nothing is slowing it down.") == 1


@pytest.mark.parametrize("answer", [
    "It will slow down and eventually stop",
    "It does not keep the same speed because there is no force",
    "Its speed is not constant speed, there is a net force",
])
def test_negated_or_wrong_answers_get_no_full_credit(answer):
    assert score("inertia_2", answer) < 1


@pytest.mark.parametrize("text,tokens", [
    ("12km/s", "12 km s"), ("seven hundred newtons", "700 n"), ("3,000 N", "3000 n"),
    ("one hundred and fifty", "150"), ("twenty five metres per second", "25 m s"),
    ("5 m/s\u00b2", "5 m s 2"),
])
def test_normalise_spellings(text, tokens):
    assert normalise(text) == tokens.split()
