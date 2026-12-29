import json

import httpx
import pytest

from tests.server.helpers import WRITTEN, Student
from stillknows.server.grading import grade
from stillknows.server.settings import Settings


@pytest.mark.parametrize("answer,score,tag", [
    ("Nothing is needed: inertia.", 1.0, None),
    ("inertia", 0.5, None),
    ("The force of the hit is still pushing it", 0.0, "force-needed"),
    ("No force is needed, because of INERTIA!", 1.0, None),   # negated wrong phrase
    ("banana", 0.0, None),
])
def test_keyword_grader(answer, score, tag):
    g = grade(WRITTEN, answer)
    assert (g.correct, g.misconception, g.grader) == (score, tag, "keywords")


def reply(text, stop_reason="end_turn"):
    return httpx.Response(200, json={"stop_reason": stop_reason, "content": [
        {"type": "thinking", "thinking": ""}, {"type": "text", "text": text}]})


def test_llm_request_carries_only_question_rubric_answer():
    seen = []

    def handler(request):
        seen.append(request)
        return reply('{"score": 0.75}')

    g = grade(WRITTEN, "my words", use_llm=True, api_key="k",
              transport=httpx.MockTransport(handler))
    assert (g.correct, g.grader) == (0.75, "llm")
    (request,) = seen
    assert str(request.url) == "https://api.anthropic.com/v1/messages"
    assert request.headers["x-api-key"] == "k" and request.headers["anthropic-version"]
    body = json.loads(request.content)
    assert body["model"] == "claude-haiku-5-5"
    assert json.loads(body["messages"][0]["content"]) == {
        "question": WRITTEN["prompt"], "rubric": WRITTEN["rubric"], "answer": "my words"}
    assert "SECRET-MODEL-ANSWER" not in request.content.decode()


def timeout(request):
    raise httpx.ConnectTimeout("t", request=request)


@pytest.mark.parametrize("handler", [
    timeout,
    lambda r: httpx.Response(529, json={}),
    lambda r: httpx.Response(200, text="not json"),
    lambda r: reply('{"score": 3}'),
    lambda r: reply('{"score": true}'),
    lambda r: reply("great answer"),
    lambda r: reply('{"score": 1}', "refusal"),
    lambda r: reply('{"score": 1}', "max_tokens"),
])
def test_llm_failure_falls_back_to_keywords(handler):
    g = grade(WRITTEN, "inertia", use_llm=True, api_key="k",
              transport=httpx.MockTransport(handler))
    assert (g.correct, g.grader) == (0.5, "keywords")


@pytest.mark.parametrize("env,enabled", [
    ({}, False),
    ({"ANTHROPIC_API_KEY": "k"}, False),
    ({"STILLKNOWS_LLM_GRADER": "1"}, False),
    ({"ANTHROPIC_API_KEY": "k", "STILLKNOWS_LLM_GRADER": "1"}, True),
])
def test_llm_needs_both_variables(monkeypatch, env, enabled):
    for name in ("ANTHROPIC_API_KEY", "STILLKNOWS_LLM_GRADER"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    assert Settings.from_env().llm_grader is enabled


@pytest.mark.parametrize("enabled,grader,calls", [(False, "keywords", 0), (True, "llm", 1)])
def test_llm_through_the_api(make, enabled, grader, calls):
    seen = []

    def handler(request):
        seen.append(request)
        return reply('{"score": 1}')

    client = make([{"id": "written", "name": "W", "processes": []}], [WRITTEN],
                  transport=httpx.MockTransport(handler), llm_grader=enabled, api_key="k")
    s = Student(client)
    s.next()
    r = s.answer("w1", "inertia").json()
    assert r["grader"] == grader and len(seen) == calls
