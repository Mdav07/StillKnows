"""Answers the keyword grader once got wrong, found in a review of all 48 questions.

Written by an AI agent, not by students.
"""
import json
from pathlib import Path

import pytest

from stillknows.server.grading import grade

QUESTIONS = {q["id"]: q for q in json.loads(
    (Path(__file__).resolve().parents[2] / "content" / "questions.json").read_text(encoding="utf-8"))}


@pytest.mark.parametrize("question_id,answer", [
    ("third_4", "The forces act on different objects. The horse pulls harder on the cart than "
                "friction does, so there is a net force on the cart."),
    ("fall_4", "They land at the same time because there is no air. On Earth the hammer falls "
               "faster because of air resistance on the feather."),
    ("inertia_4", "In a straight line along the tangent, away from the centre, because no net "
                  "force acts on it."),
    ("second_2", "It stays the same. Doubling the force means acceleration doubles, but doubling "
                 "the mass halves it again."),
    ("graph_2", "Acceleration is 2 m/s². Distance = half of 32 m = 16 m."),
    ("inertia_6", "150 N, because the speed is steady so net force is zero. If it were less than "
                  "150 N the sled would speed up."),
    ("second_6", "25 / 5 = 5"),
    ("fall_2", "Velocity 0, acceleration g downwards"),
    ("friction_6", "Friction, exerted by the road."),
])
def test_right_answers_get_full_marks(question_id, answer):
    result = grade(QUESTIONS[question_id], answer)
    assert (result.correct, result.misconception) == (1.0, None)


@pytest.mark.parametrize("question_id,answer,misconception", [
    ("second_6", "35 / 5 = 7", "applied_not_net"),
    ("second_6", "I don't know, the box is 5 kg", None),
    ("friction_2", "50 N, opposite to your 20 N push", "static_friction_is_max"),
    ("graph_6", "It slows to 0 m/s at 3 s, then reverses. Displacement is 18 m.", None),
    ("graph_6", "It reverses. The displacement is 36 m.", "value_vs_rate"),
    ("fall_2", "Velocity is 9.8 m/s² and it is about to go down", None),
    ("friction_6", "Friction acts backwards from the road, so it is the engine that moves it "
                   "forwards", "friction_opposes_motion"),
    ("friction_6", "It is the engine force that pushes the car forwards", "self_force"),
])
def test_wrong_answers_do_not_get_full_marks(question_id, answer, misconception):
    result = grade(QUESTIONS[question_id], answer)
    assert result.correct < 1
    assert result.misconception == misconception
