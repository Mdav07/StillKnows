import pytest

from stillknows.server.content import Content
from stillknows.server.selection import select


def step(s, answer="good", confidence=0.5):
    n = s.next()
    assert not n["done"], n
    r = s.answer(n["question"]["id"], answer, confidence)
    assert r.status_code == 200, r.text
    return n["mode"], n["question"]["id"], r.json()


def test_new_skills_in_content_order_then_done(student):
    ids = [step(student)[1] for _ in range(3)]
    assert ids == ["alpha-1", "beta-1", "gamma-1"]
    assert student.next()["question"]["id"] == "w1"
    student.answer("w1", "nothing, because of inertia")
    done = student.next()
    assert done["done"] and 0 < done["next_due_days"] < 7


def test_refetch_keeps_the_same_question(student):
    assert student.next() == student.next()


def test_due_review_comes_before_new_skills(student, clock):
    step(student)
    clock.days(3)
    mode, qid, _ = step(student)
    assert (mode, qid) == ("practice", "alpha-2")   # not the question just seen


def test_confident_wrong_is_rechecked_early(student, clock):
    step(student, "bad", 0.9)
    assert student.next()["question"]["id"] == "beta-1"
    clock.days(11 / 1440)                            # ten minutes later, before new skills
    assert student.next()["question"]["id"] == "alpha-2"


def test_recheck_after_two_other_answers(student):
    step(student, "bad", 0.9)
    step(student)
    step(student)
    assert student.next()["question"]["id"] == "alpha-2"


def test_unsure_wrong_is_not_rechecked_early(student, clock):
    step(student, "bad", 0.2)
    clock.days(11 / 1440)
    assert student.next()["question"]["id"] == "beta-1"


def test_rechecks_stop_after_two(only):
    s = only("alpha")
    for _ in range(3):
        step(s, "bad", 1.0)
    n = s.next()
    assert n["done"] and n["next_due_days"] > 0


@pytest.mark.parametrize("wait,mode", [(7, "check7"), (28, "check28")])
def test_check_has_all_help_off(only, clock, wait, mode):
    s = only("alpha", "beta")
    step(s)
    clock.days(wait)
    n = s.next()
    assert n["mode"] == mode and n["question"]["id"] in {"alpha-h1", "alpha-h2"}
    qid = n["question"]["id"]
    assert s.hint(qid).status_code == 409
    r = s.answer(qid, "bad", 1.0).json()
    assert r["explanation"] is None and r["misconception"] is None and not r["can_hint"]
    assert s.hint(qid).status_code == 409
    assert s.answer(qid).status_code == 409          # no retry


def test_both_checks_use_different_unseen_problems(only, clock):
    s = only("alpha")
    step(s)
    clock.days(6.9)
    assert step(s)[0] == "practice"
    clock.days(0.2)
    first = step(s)
    clock.days(21)
    second = step(s)
    assert (first[0], second[0]) == ("check7", "check28")
    assert {first[1], second[1]} == {"alpha-h1", "alpha-h2"}
    clock.days(100)
    for _ in range(4):
        n = s.next()
        if n["done"]:
            break
        assert n["mode"] == "practice" and "-h" not in n["question"]["id"]
        s.answer(n["question"]["id"])


def test_done_reports_time_to_next_check_when_it_comes_first():
    content = Content(
        skills={"alpha": {"id": "alpha"}},
        questions={q: {"id": q, "skill_id": "alpha", "holdout": q != "a"} for q in ("a", "h")},
        processes={}, misconceptions={})
    attempt = {"id": 1, "question_id": "a", "skill_id": "alpha", "mode": "practice",
               "t_days": 100.0, "correct": 1.0, "confidence": 0.5, "assisted": 0}
    # The next review is 40 days off, so the 7-day check is due sooner.
    pick, wait = select(content, "s", [attempt], {"alpha": 140.0}, 101.0)
    assert pick is None and wait == pytest.approx(6.0)
