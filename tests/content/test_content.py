"""Schema and consistency tests for content/*.json (see docs/CONTRACTS.md)."""
import json
import re
from collections import Counter
from itertools import combinations
from pathlib import Path

import pytest

CONTENT = Path(__file__).resolve().parents[2] / "content"


def load(name):
    return json.loads((CONTENT / name).read_text(encoding="utf-8"))


PROCESSES = load("processes.json")
SKILLS = load("skills.json")
MISCONCEPTIONS = load("misconceptions.json")
QUESTIONS = load("questions.json")

PROCESS_IDS = {p["id"] for p in PROCESSES}
SKILL_IDS = {s["id"] for s in SKILLS}
MIS_IDS = {m["id"] for m in MISCONCEPTIONS}

CORTEX = (
    "bankssts caudalanteriorcingulate caudalmiddlefrontal cuneus entorhinal fusiform "
    "inferiorparietal inferiortemporal isthmuscingulate lateraloccipital lateralorbitofrontal "
    "lingual medialorbitofrontal middletemporal parahippocampal paracentral parsopercularis "
    "parsorbitalis parstriangularis pericalcarine postcentral posteriorcingulate precentral "
    "precuneus rostralanteriorcingulate rostralmiddlefrontal superiorfrontal superiorparietal "
    "superiortemporal supramarginal frontalpole temporalpole transversetemporal insula"
).split()
REGIONS = {f"{h}_{n}" for h in "LR" for n in CORTEX} | {
    h + n for h in "LR" for n in ("accumb", "amyg", "caud", "hippo", "pal", "put", "thal")
}
by_id = pytest.mark.parametrize("q", QUESTIONS, ids=[q["id"] for q in QUESTIONS])


def unique(values):
    return len(values) == len(set(values))


def test_region_list_is_82():
    assert len(REGIONS) == 82


def test_ids_unique():
    for items in (PROCESSES, SKILLS, MISCONCEPTIONS, QUESTIONS):
        assert unique([x["id"] for x in items])
    assert unique([q["prompt"] for q in QUESTIONS])


def test_processes():
    assert len(PROCESSES) >= 10
    for p in PROCESSES:
        assert set(p) == {"id", "name", "regions", "evidence"}
        assert p["name"] and p["regions"] and unique(p["regions"]), p["id"]
        assert set(p["regions"]) <= REGIONS, p["id"]
        assert p["evidence"], p["id"]
        for e in p["evidence"]:
            assert set(e) == {"note", "url", "strength"} and e["note"]
            assert re.fullmatch(r"https://doi\.org/10\.\d{4,9}/\S+", e["url"])
            assert e["strength"] in {"strong", "mixed", "contested"}
    assert unique([frozenset(p["regions"]) for p in PROCESSES])


def test_skills_use_differing_process_sets():
    assert len(SKILLS) >= 8
    for s in SKILLS:
        assert set(s) == {"id", "name", "processes"}
        assert s["processes"] and unique(s["processes"])
        assert set(s["processes"]) <= PROCESS_IDS, s["id"]
    for a, b in combinations(SKILLS, 2):
        assert set(a["processes"]) != set(b["processes"]), (a["id"], b["id"])
    assert set().union(*(s["processes"] for s in SKILLS)) == PROCESS_IDS
    overlaps = {len(set(a["processes"]) & set(b["processes"])) for a, b in combinations(SKILLS, 2)}
    assert len(overlaps) > 2


def test_counts_per_skill():
    assert len(QUESTIONS) >= 48
    for sid in SKILL_IDS:
        qs = [q for q in QUESTIONS if q["skill_id"] == sid]
        assert sum(not q["holdout"] for q in qs) >= 2, sid
        assert sum(q["holdout"] for q in qs) >= 2, sid
        for held in (False, True):
            assert {q["kind"] for q in qs if q["holdout"] is held} == {"mc", "written"}, sid


def test_misconceptions_complete_and_used():
    for m in MISCONCEPTIONS:
        assert set(m) == {"id", "name", "confrontation"}
        assert m["name"] and len(m["confrontation"]) > 80
    used = set()
    for q in QUESTIONS:
        if q["kind"] == "mc":
            used |= {c["misconception"] for c in q["choices"] if c["misconception"]}
        else:
            used |= {w["misconception"] for w in q["keywords"]["wrong"]}
    assert used == MIS_IDS


@by_id
def test_question_schema(q):
    common = {"id", "skill_id", "kind", "prompt", "answer", "explanation", "hints", "holdout", "difficulty"}
    extra = {"choices"} if q["kind"] == "mc" else {"rubric", "keywords"}
    assert q["kind"] in {"mc", "written"}
    assert set(q) == common | extra
    assert q["skill_id"] in SKILL_IDS
    assert q["prompt"] and q["explanation"]
    assert isinstance(q["holdout"], bool)
    assert q["difficulty"] in {1, 2, 3}
    assert len(q["hints"]) == 2 and all(q["hints"]) and q["hints"][0] != q["hints"][1]


@by_id
def test_answer_consistency(q):
    if q["kind"] == "mc":
        ids = [c["id"] for c in q["choices"]]
        assert len(ids) == 4 and unique(ids) and unique([c["text"] for c in q["choices"]])
        assert q["answer"] in ids
        for c in q["choices"]:
            assert set(c) == {"id", "text", "misconception"}
            assert c["misconception"] is None or c["misconception"] in MIS_IDS
            if c["id"] == q["answer"]:
                assert c["misconception"] is None
        return
    assert q["rubric"] and set(q["keywords"]) == {"required", "wrong"}
    assert q["keywords"]["required"]
    for group in q["keywords"]["required"]:
        assert group and all(k == k.lower() and k.strip() for k in group)
    for w in q["keywords"]["wrong"]:
        assert set(w) == {"any", "misconception"} and w["misconception"] in MIS_IDS
        assert w["any"] and all(k == k.lower() for k in w["any"])


@by_id
def test_hints_do_not_give_the_answer_away(q):
    hints = [h.lower() for h in q["hints"]]
    if q["kind"] == "mc":
        right = next(c["text"] for c in q["choices"] if c["id"] == q["answer"]).lower().rstrip(".")
        assert not any(right in h for h in hints)
        return
    both = " ".join(hints)
    assert not all(any(k in both for k in g) for g in q["keywords"]["required"])


def test_mc_answer_position_varies():
    counts = Counter(q["answer"] for q in QUESTIONS if q["kind"] == "mc")
    assert set(counts) == set("abcd")
    assert max(counts.values()) <= sum(counts.values()) / 2


# The checks below run the answers through the grader the server actually uses.
QUESTION = {q["id"]: q for q in QUESTIONS}
WRITTEN = [q for q in QUESTIONS if q["kind"] == "written"]


@pytest.mark.parametrize("q", WRITTEN, ids=[q["id"] for q in WRITTEN])
def test_keyword_grader_accepts_model_answer_and_catches_wrong_phrases(q):
    grading = pytest.importorskip("stillknows.server.grading")
    got = grading.grade_keywords(q, q["answer"])
    assert (got.correct, got.misconception) == (1.0, None)
    for w in q["keywords"]["wrong"]:
        for phrase in w["any"]:
            assert grading.grade_keywords(q, phrase).misconception == w["misconception"], phrase


CORRECT = {
    "inertia_2": "It won't slow down. It keeps going at the same speed in a straight line since there are no forces on it.",
    "inertia_4": "It flies off in a straight line, a tangent. It does not keep curving because nothing is pulling it.",
    "inertia_6": "They balance because it moves at a constant speed.",
    "net_2": "Its weight pulls down and the table pushes up. These are balanced.",
    "net_4": "700 N acting upwards so the forces cancel.",
    "net_6": "90 - 40 = 50",
    "second_4": "a = 12/6 = 2 so F = 1500 x 2 = 3,000 N",
    "second_6": "(35-10)/5 = 5 m/s^2",
    "fall_2": "velocity is 0 but acceleration is 9.8 m/s² downward",
    "fall_6": "10 m/s^2 gravity means it is going 10 m/s downwards",
    "friction_2": "20N, opposing my push",
    "friction_4": "friction acts backwards so it decelerates. It doesn't run out of force.",
    "graph_2": "a = 2 m/s^2 and it goes 16 metres",
    "graph_6": "it slows, stops, then reverses. displacement is 0",
    "proj_6": "2 seconds in the air and it lands 16 m away",
}
WRONG = {
    "inertia_2": ("The force runs out so it will slow down.", "impetus"),
    "inertia_4": ("It keeps curving in a circle.", "outward_or_curved_path"),
    "inertia_6": ("It is less than 150 N because the sled moves forwards.", "force_gives_speed"),
    "second_6": ("35/5 = 7 m/s^2", "applied_not_net"),
    "fall_2": ("Both are zero at the top.", "top_means_no_acceleration"),
    "fall_4": ("The hammer lands first.", "heavy_falls_faster"),
    "friction_2": ("The friction is 50 N.", "static_friction_is_max"),
    "proj_4": ("The dropped marble lands first.", "sideways_changes_fall"),
}


@pytest.mark.parametrize("qid", CORRECT)
def test_plausible_correct_phrasings_get_full_marks(qid):
    grading = pytest.importorskip("stillknows.server.grading")
    got = grading.grade_keywords(QUESTION[qid], CORRECT[qid])
    assert (got.correct, got.misconception) == (1.0, None)


@pytest.mark.parametrize("qid", WRONG)
def test_typical_wrong_answers_are_tagged(qid):
    grading = pytest.importorskip("stillknows.server.grading")
    answer, misconception = WRONG[qid]
    got = grading.grade_keywords(QUESTION[qid], answer)
    assert (got.correct, got.misconception) == (0.0, misconception)


def test_content_loads_in_the_server():
    content = pytest.importorskip("stillknows.server.content")
    loaded = content.load_content(CONTENT)
    assert len(loaded.questions) == len(QUESTIONS)
