"""Simulation endpoint, dashboard misconceptions and "don't know"."""
from stillknows import model
from tests.server.helpers import Student


def idk(s, question_id, **extra):
    body = {"question_id": question_id, "dont_know": True, "response_s": 4, **extra}
    return s.client.post("/api/attempts", json=body, headers=s.auth)


def test_simulation_is_public_labelled_and_computed_from_the_model(client):
    r = client.get("/api/simulation/maya_dev").json()
    live = model.maya_dev()
    assert "SIMULATION" in r["label"] and r["delay_days"] == 7
    maya, dev = r["students"]
    assert set(maya) == set(dev) == {"name", "schedule", "half_life_days", "recall"}
    assert (maya["half_life_days"], maya["recall"]) == (
        live["maya"].half_life_days, live["maya"].recall_later)
    assert (dev["half_life_days"], dev["recall"]) == (
        live["dev"].half_life_days, live["dev"].recall_later)
    assert maya["schedule"] == "5 correct answers in one evening, 5 minutes apart"
    assert dev["schedule"] == "5 correct answers spread out, at gaps of 1, 2, 4, 7 days"


def test_dont_know_scores_zero_explains_and_rechecks(only, clock, tmp_path):
    s = only("alpha")
    qid = s.next()["question"]["id"]
    r = idk(s, qid).json()
    assert r["correct"] == 0 and r["misconception"] is None and r["grader"] == "choice"
    assert r["explanation"] == "SECRET-EXPLANATION" and r["can_hint"]
    assert r["half_life_before_days"] is None and r["half_life_days"] > 0
    d = s.dashboard()
    assert d["misconceptions"] == [] and d["calibration"] == []
    clock.days(11 / 1440)
    assert s.next()["mode"] == "practice"          # early recheck after 10 minutes
    second = s.answer(s.next()["question"]["id"]).json()
    assert second["half_life_before_days"] == r["half_life_days"]


def test_dont_know_in_a_check_reveals_nothing(only, clock):
    s = only("alpha")
    s.answer(s.next()["question"]["id"])
    clock.days(7)
    check = s.next()
    assert check["mode"] == "check7"
    r = idk(s, check["question"]["id"]).json()
    assert (r["correct"], r["explanation"], r["misconception"], r["can_hint"]) == (
        0, None, None, False)


def test_dont_know_validation(student):
    qid = student.next()["question"]["id"]
    assert idk(student, qid, answer="good").status_code == 422
    missing = {"question_id": qid, "response_s": 4}
    for body in (missing, {**missing, "dont_know": False}, {**missing, "answer": "good"},
                 {**missing, "dont_know": "true"}):
        r = student.client.post("/api/attempts", json=body, headers=student.auth)
        assert r.status_code == 422, body


def test_misconceptions_listed_counted_and_resolved(only, clock):
    s = only("alpha", "beta")
    for _ in range(2):                              # one wrong answer on each skill
        s.answer(s.next()["question"]["id"], "bad")
    (m,) = s.dashboard()["misconceptions"]
    assert m == {"id": "force-needed", "name": "Motion needs force",
                 "confrontation": "SECRET-CONFRONTATION", "skill_name": "Beta", "count": 2}
    qid = s.next()
    assert qid["done"] or qid["mode"] == "practice"
    clock.days(1)
    s.answer(s.next()["question"]["id"], "good")    # unaided success puts it right
    assert s.dashboard()["misconceptions"] == []


def test_checks_neither_show_nor_change_misconceptions(only, clock):
    s = only("alpha")
    s.answer(s.next()["question"]["id"], "bad")
    before = s.dashboard()["misconceptions"]
    assert before
    clock.days(7)
    check = s.next()
    assert check["mode"] == "check7"
    assert s.dashboard()["misconceptions"] == []    # withheld while the check is open
    s.answer(check["question"]["id"], "good")
    assert s.dashboard()["misconceptions"] == before


def test_new_student_sees_no_one_elses(client):
    a, b = Student(client), Student(client)
    a.answer(a.next()["question"]["id"], "bad")
    assert b.dashboard()["misconceptions"] == []
