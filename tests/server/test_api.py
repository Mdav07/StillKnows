import json
import sqlite3

from tests.server.helpers import Student


def test_age_gate_and_strict_input(client):
    assert client.post("/api/students", json={"age_13_or_over": False}).status_code == 400
    for body in ({}, {"age_13_or_over": "true"}, {"age_13_or_over": True, "name": "Maya"}):
        r = client.post("/api/students", json=body)
        assert r.status_code == 422 and isinstance(r.json()["detail"], str)


def test_token_is_random_and_stored_hashed(client, tmp_path):
    a, b = Student(client), Student(client)
    assert a.token != b.token and a.id != b.id and len(a.token) >= 40
    dump = "\n".join(sqlite3.connect(tmp_path / "t.db").iterdump())
    assert a.token not in dump and b.token not in dump


def test_auth_required(client):
    for method, url in [("get", "/api/next"), ("get", "/api/dashboard"),
                        ("delete", "/api/students/me")]:
        for headers in ({}, {"Authorization": "Bearer nope"}, {"Authorization": "Basic x"}):
            r = client.request(method, url, headers=headers)
            assert r.status_code == 401 and isinstance(r.json()["detail"], str)


def test_delete_removes_every_row(client, tmp_path):
    gone, kept = Student(client), Student(client)
    for s in (gone, kept):
        s.answer(s.next()["question"]["id"], "bad")
    r = client.delete("/api/students/me", headers=gone.auth)
    assert r.json() == {"deleted": True}
    assert client.get("/api/next", headers=gone.auth).status_code == 401
    con = sqlite3.connect(tmp_path / "t.db")
    tables = [t for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'")
              if t != "sqlite_sequence"]
    for table in tables:
        assert gone.id not in str(con.execute(f"SELECT * FROM {table}").fetchall()), table
    assert gone.id.encode() not in (tmp_path / "t.db").read_bytes()
    for table in ("students", "attempts", "skill_states", "served"):
        column = "id" if table == "students" else "student_id"
        query = f"SELECT COUNT(*) FROM {table} WHERE {column} = ?"
        assert con.execute(query, (kept.id,)).fetchone()[0] == 1


def test_no_answer_key_before_answering(student):
    payload = student.next()
    q = payload["question"]
    assert set(q) == {"id", "skill_id", "skill_name", "kind", "prompt", "choices", "brain"}
    assert all(set(c) == {"id", "text"} for c in q["choices"])
    assert "SECRET" not in json.dumps(payload) and "force-needed" not in json.dumps(payload)


def test_written_question_hides_key(only):
    s = only("written")
    payload = s.next()
    assert payload["question"]["choices"] == []
    assert "SECRET" not in json.dumps(payload)


def test_wrong_answer_explains_then_hints_then_one_retry(student):
    qid = student.next()["question"]["id"]
    r = student.hint(qid)
    assert r.status_code == 409 and "SECRET" not in r.text
    first = student.answer(qid, "bad", 0.9).json()
    assert first["correct"] == 0 and first["can_hint"] and first["grader"] == "choice"
    assert first["explanation"] == "SECRET-EXPLANATION"
    assert first["misconception"]["confrontation"] == "SECRET-CONFRONTATION"
    assert first["half_life_days"] > 0 and first["next_review_days"] >= 0
    assert student.hint(qid).json() == {"hint": "SECRET-HINT-1", "remaining": 1}
    assert student.hint(qid).json() == {"hint": "SECRET-HINT-2", "remaining": 0}
    assert student.hint(qid).status_code == 409
    retry = student.answer(qid, "good").json()
    assert retry["correct"] == 1 and not retry["can_hint"] and retry["misconception"] is None
    assert student.answer(qid).status_code == 409   # only one retry
    assert student.hint(qid).status_code == 409


def test_retry_is_recorded_as_assisted(student, tmp_path):
    qid = student.next()["question"]["id"]
    student.answer(qid, "bad")
    student.answer(qid, "good")
    con = sqlite3.connect(tmp_path / "t.db")
    assert [r for (r,) in con.execute("SELECT assisted FROM attempts ORDER BY id")] == [0, 1]


def test_no_retry_after_correct_answer_or_after_moving_on(student):
    qid = student.next()["question"]["id"]
    assert not student.answer(qid).json()["can_hint"]
    assert student.answer(qid).status_code == 409
    assert student.hint(qid).status_code == 409
    second = student.next()["question"]["id"]
    student.answer(second, "bad")
    student.next()
    assert student.answer(second).status_code == 409


def test_hints_fade_after_unaided_success(only, clock):
    s = only("alpha")
    s.answer(s.next()["question"]["id"])
    clock.days(3)
    qid = s.next()["question"]["id"]
    s.answer(qid, "bad")
    assert s.hint(qid).json()["remaining"] == 0


def test_only_the_served_question_can_be_answered(student):
    assert student.answer("alpha-1").status_code == 409
    student.next()
    assert student.answer("alpha-h1").status_code == 409   # holdout cannot be probed
    assert student.answer("nope").status_code == 404


def test_attempt_validation(student):
    qid = student.next()["question"]["id"]
    good = {"question_id": qid, "answer": "good", "confidence": 0.5, "jol": 0.5,
            "response_s": 3}
    bad = [{"confidence": 1.1}, {"jol": -0.1}, {"response_s": -1}, {"response_s": 1e9},
           {"answer": "  "}, {"answer": "x" * 2001}, {"answer": "not-a-choice"},
           {"extra": 1}, {"confidence": None}, {"mode": "check7"}]
    for change in bad:
        r = student.client.post("/api/attempts", json={**good, **change}, headers=student.auth)
        assert r.status_code == 422, change
        assert isinstance(r.json()["detail"], str)
    for raw in ("NaN", "Infinity"):
        content = json.dumps(good).replace('"confidence": 0.5', f'"confidence": {raw}')
        r = student.client.post("/api/attempts", content=content,
                                headers={**student.auth, "Content-Type": "application/json"})
        assert r.status_code == 422, raw
    assert student.client.post("/api/attempts", json=good,
                               headers=student.auth).status_code == 200


def test_dashboard(student):
    empty = student.dashboard()
    assert empty.pop("confidence")["kind"] == "too_few"
    assert empty == {"skills": [], "calibration": [], "brain": [], "next_steps": [],
                     "brain_in_forecast": False, "misconceptions": []}
    student.answer(student.next()["question"]["id"], "good", 1.0)
    student.answer(student.next()["question"]["id"], "bad", 0.9)
    d = student.dashboard()
    assert [s["id"] for s in d["skills"]] == ["alpha", "beta"]
    s = d["skills"][0]
    assert 1 >= s["recall_now"] > s["recall_7"] > s["recall_28"] >= 0
    assert s["half_life_days"] > 0 and s["next_review_days"] >= 0
    (row,) = d["calibration"]
    assert (row["said_low"], row["said_high"], row["n"], row["right_rate"]) == (0.8, 1.0, 2, 0.5)
    assert abs(row["said_mean"] - 0.95) < 1e-9
    assert {r["region_id"] for r in d["brain"]} == {"Lhippo", "L_precuneus"}
    assert d["brain"][0] == {"region_id": "Lhippo", "label": "Left hippocampus",
                             "process": "Memory retrieval",
                             "evidence_url": "https://example.org/e", "strength": "strong"}


def test_brain_nudge_needs_gamma_and_relatedness(only, tmp_path):
    def forecast(s):
        for _ in range(2):
            s.answer(s.next()["question"]["id"])
        d = s.dashboard()
        return d["skills"][0]["half_life_days"], d["brain_in_forecast"]

    base, flag = forecast(only("alpha", "beta", gamma=0.5))   # no file: zeros
    assert not flag
    (tmp_path / "relatedness.json").write_text(json.dumps(
        {"skill_ids": ["beta", "alpha"], "matrix": [[0, 1], [1, 0]], "meta": {}}))
    nudged, flag = forecast(only("alpha", "beta", gamma=0.5))
    assert flag and nudged > base
    off, flag = forecast(only("alpha", "beta"))               # gamma 0
    assert not flag and off == base


def test_config_and_demo_clock(make):
    client = make()
    assert client.get("/api/config").json() == {"demo": False}
    assert client.post("/api/demo/advance", json={"days": 1}).status_code == 404
    demo = make(demo=True)
    assert demo.get("/api/config").json() == {"demo": True}
    for days in (0, -1, 1e9):
        assert demo.post("/api/demo/advance", json={"days": days}).status_code == 422
    s = Student(demo)
    s.answer(s.next()["question"]["id"])
    assert demo.post("/api/demo/advance", json={"days": 7}).json() == {"offset_days": 7}
    assert s.next()["mode"] == "check7"


def test_static_files_served_but_content_is_not(make, tmp_path):
    for sub, name in (("app", "index.html"), ("brain", "viewer.js")):
        (tmp_path / "web" / sub).mkdir(parents=True)
        (tmp_path / "web" / sub / name).write_text(f"// {sub}")
    client = make()
    assert client.get("/").text == "// app"
    js = client.get("/brain/viewer.js")
    assert js.text == "// brain" and "javascript" in js.headers["content-type"]
    assert client.get("/api/config").status_code == 200
    for url in ("/content/questions.json", "/%2e%2e/content/questions.json",
                "/brain/..%2f..%2fcontent/questions.json"):
        assert "SECRET" not in client.get(url).text


def test_missing_content_is_a_clean_503(client, tmp_path):
    s = Student(client)
    (tmp_path / "content" / "questions.json").unlink()
    r = client.get("/api/next", headers=s.auth)
    assert r.status_code == 503 and isinstance(r.json()["detail"], str)
