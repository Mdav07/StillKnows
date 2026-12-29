"""Fixture content and a small API client for the server tests."""
import json


START = 1_800_000_000.0  # fixed clock, seconds


def _mc(qid, skill, holdout=False, difficulty=1):
    return {
        "id": qid, "skill_id": skill, "kind": "mc", "prompt": f"prompt {qid}",
        "choices": [{"id": "good", "text": "A", "misconception": None},
                    {"id": "bad", "text": "B", "misconception": "force-needed"}],
        "answer": "good", "explanation": "SECRET-EXPLANATION",
        "hints": ["SECRET-HINT-1", "SECRET-HINT-2"], "holdout": holdout,
        "difficulty": difficulty,
    }


WRITTEN = {
    "id": "w1", "skill_id": "written", "kind": "written",
    "prompt": "What keeps the puck moving?",
    "answer": "SECRET-MODEL-ANSWER nothing is needed because of inertia",
    "rubric": ["SECRET-RUBRIC no force is needed", "names inertia"],
    "keywords": {"required": [["no force", "nothing"], ["inertia"]],
                 "wrong": [{"any": ["force of the hit", "force is needed"],
                            "misconception": "force-needed"}]},
    "explanation": "SECRET-EXPLANATION", "hints": ["SECRET-HINT-1", "SECRET-HINT-2"],
    "holdout": False, "difficulty": 2,
}


def write_content(directory, skills, questions):
    directory.mkdir(exist_ok=True)
    files = {
        "skills": skills,
        "questions": questions,
        "processes": [{"id": "retrieval", "name": "Memory retrieval",
                       "regions": ["Lhippo", "L_precuneus"],
                       "evidence": [{"note": "n", "url": "https://example.org/e",
                                     "strength": "strong"}]}],
        "misconceptions": [{"id": "force-needed", "name": "Motion needs force",
                            "confrontation": "SECRET-CONFRONTATION"}],
    }
    for name, value in files.items():
        (directory / f"{name}.json").write_text(json.dumps(value), encoding="utf-8")


def default_content():
    skills = [{"id": s, "name": s.title(), "processes": ["retrieval"]}
              for s in ("alpha", "beta", "gamma", "written")]
    questions = []
    for s in ("alpha", "beta", "gamma"):
        questions += [_mc(f"{s}-1", s), _mc(f"{s}-2", s, difficulty=2),
                      _mc(f"{s}-h1", s, holdout=True), _mc(f"{s}-h2", s, holdout=True)]
    return skills, questions + [WRITTEN]


class Clock:
    def __init__(self):
        self.t = START

    def __call__(self):
        return self.t

    def days(self, n):
        self.t += n * 86400


class Student:
    def __init__(self, client):
        self.client = client
        body = client.post("/api/students", json={"age_13_or_over": True}).json()
        self.id, self.token = body["student_id"], body["token"]
        self.auth = {"Authorization": f"Bearer {self.token}"}

    def next(self):
        r = self.client.get("/api/next", headers=self.auth)
        assert r.status_code == 200, r.text
        return r.json()

    def answer(self, question_id, answer="good", confidence=0.5, **extra):
        body = {"question_id": question_id, "answer": answer, "confidence": confidence,
                "jol": 0.5, "response_s": 10, **extra}
        return self.client.post("/api/attempts", json=body, headers=self.auth)

    def hint(self, question_id):
        return self.client.post("/api/hint", json={"question_id": question_id},
                                headers=self.auth)

    def dashboard(self):
        return self.client.get("/api/dashboard", headers=self.auth).json()
