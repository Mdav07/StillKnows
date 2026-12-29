"""The what-if explorer: a SIMULATION computed from the model on request."""
import pytest

from stillknows import model

URL = "/api/simulation/whatif"
SPACED = {"days": "0,1,3,7,14", "per_day": 1}


def get(client, **params):
    reply = client.get(URL, params=params)
    assert reply.status_code == 200, reply.text
    return reply.json()


def test_needs_no_token_and_is_labelled_a_simulation(client):
    data = get(client, **SPACED)
    assert data["label"] == model.LABEL
    assert "SIMULATION" in data["label"]


def test_presets_match_the_model_and_maya_dev(client):
    data = get(client, **SPACED)
    expected = model.maya_dev()
    for part, name in (("plan", "dev"), ("crammed", "maya")):
        assert data[part]["half_life_days"] == pytest.approx(expected[name].half_life_days)
        assert data[part]["recall_7"] == pytest.approx(expected[name].recall_later)
    assert data["plan"]["recall_28"] == pytest.approx(
        model.maya_dev(later_days=28)["dev"].recall_later)
    assert get(client, days="0", per_day=5)["plan"] == data["crammed"]


def test_spacing_beats_cramming_the_same_number_of_answers(client):
    data = get(client, **SPACED)
    assert data["plan"]["answers"] == data["crammed"]["answers"] == 5
    for key in ("half_life_days", "recall_7", "recall_28"):
        assert data["plan"][key] > data["crammed"][key]


def test_curve_starts_full_falls_and_agrees_with_the_headline(client):
    plan = get(client, **SPACED)["plan"]
    curve = plan["curve"]
    assert curve[0] == {"t": 0, "recall": 1.0}
    assert curve[-1]["t"] == 28
    assert all(a["recall"] >= b["recall"] for a, b in zip(curve, curve[1:]))
    at = {p["t"]: p["recall"] for p in curve}
    assert (at[7], at[28]) == (plan["recall_7"], plan["recall_28"])


def test_day_order_does_not_matter_and_per_day_defaults_to_one(client):
    assert get(client, days="14,0,7,3,1") == get(client, **SPACED)


def test_largest_allowed_plan(client):
    days = ",".join(str(d) for d in range(15))
    plan = get(client, days=days, per_day=5)["plan"]
    assert plan["answers"] == 75
    assert plan["half_life_days"] <= model.Params().h_max


@pytest.mark.parametrize("params", [
    {},
    {"days": ""},
    {"days": "15"},
    {"days": "-1"},
    {"days": "1.5"},
    {"days": "1,1"},
    {"days": "1,01"},
    {"days": "0,"},
    {"days": "a"},
    {"days": "0\n"},
    {"days": "\u0661"},                 # a non-ASCII digit
    {"days": ",".join(["1"] * 500)},
    {"days": "0", "per_day": 0},
    {"days": "0", "per_day": 6},
    {"days": "0", "per_day": "many"},
])
def test_bad_input_is_refused_with_a_string_detail(client, params):
    reply = client.get(URL, params=params)
    assert reply.status_code == 422
    assert isinstance(reply.json()["detail"], str)
