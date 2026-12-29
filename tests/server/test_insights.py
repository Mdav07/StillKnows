from stillknows.server import insights


def answer(t, correct=1.0, confidence=0.75, assisted=0, text="x"):
    return {"t_days": t, "correct": correct, "confidence": confidence,
            "assisted": assisted, "answer": text}


def skill(recall_now, next_review_days, name="Friction", sid="friction"):
    return {"id": sid, "name": name, "recall_now": recall_now, "next_review_days": next_review_days}


def test_evidence_counts_sittings_by_gaps():
    rows = [answer(0.0), answer(0.01), answer(2.0, correct=0.5), answer(9.0)]
    assert insights.evidence(rows) == {"answers": 4, "right": 3, "sittings": 3}


def test_reason_names_bunched_or_spaced_answers():
    bunched = insights.reason({"answers": 3, "right": 3, "sittings": 1})
    spaced = insights.reason({"answers": 3, "right": 2, "sittings": 3})
    assert "one sitting" in bunched and "fade fast" in bunched
    assert "3 separate sittings" in spaced and "1 of 3 was not fully right" in spaced
    assert "rough first estimate" in insights.reason({"answers": 1, "right": 1, "sittings": 1})


def test_action_kinds():
    slipped = insights.skill_action(skill(0.2, 0), [answer(0)])
    due = insights.skill_action(skill(0.7, 0), [answer(0)])
    wait = insights.skill_action(skill(0.95, 3.2), [answer(0)])
    fix = insights.skill_action(skill(0.95, 3.2), [answer(0)], "Heavier things fall faster")
    assert (slipped["kind"], due["kind"], wait["kind"], fix["kind"]) == (
        "review_now", "review_now", "wait", "fix")
    assert "probably slipped" in slipped["why"] and "20%" in slipped["why"]
    assert wait["do"] == "Leave this for 3.2 days"
    assert "Heavier things fall faster" in fix["why"]


def test_next_steps_put_mix_ups_first_then_the_weakest():
    rows = []
    for sid, recall, review, mix in (("a", 0.9, 4, None), ("b", 0.1, 0, None),
                                     ("c", 0.4, 0, None), ("d", 0.8, 1, "Mix-up")):
        row = skill(recall, review, name=sid.upper(), sid=sid)
        row["action"] = insights.skill_action(row, [answer(0)], mix)
        rows.append(row)
    assert [s["skill_id"] for s in insights.next_steps(rows)] == ["d", "b", "c"]


def test_next_steps_when_nothing_is_due_gives_the_next_review():
    rows = []
    for sid, review in (("a", 4), ("b", 2)):
        row = skill(0.9, review, sid=sid)
        row["action"] = insights.skill_action(row, [answer(0)])
        rows.append(row)
    assert [s["skill_id"] for s in insights.next_steps(rows)] == ["b"]


def test_confidence_note():
    over = [answer(i, correct=0.0, confidence=1.0) for i in range(5)]
    under = [answer(i, correct=1.0, confidence=0.25) for i in range(5)]
    assert insights.confidence_note(over)["kind"] == "over"
    assert insights.confidence_note(under)["kind"] == "under"
    assert insights.confidence_note(over[:4])["kind"] == "too_few"
    ignored = over + [answer(9, assisted=1), answer(9, text="")]
    assert insights.confidence_note(ignored)["answers"] == 5


def test_dashboard_has_actions(student):
    student.answer(student.next()["question"]["id"], "good", 1.0)
    data = student.dashboard()
    assert data["next_steps"] and data["confidence"]["kind"] == "too_few"
    for row in data["skills"]:
        assert row["action"]["kind"] in {"fix", "review_now", "wait"}
        assert row["action"]["do"] and row["action"]["why"] and row["action"]["because"]
