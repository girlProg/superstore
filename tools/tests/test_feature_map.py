from pathlib import Path

import pytest

from superstore_tools.feature_map import FeatureMapError, Hold, Risk, Status, load, parse

REPOSITORY_MAP = Path(__file__).resolve().parents[2] / "board" / "features.yaml"


def ticket(**changes: object) -> dict[str, object]:
    valid: dict[str, object] = {
        "id": "FR-01",
        "title": "Offline registration",
        "module": "registration",
        "risk": "medium",
        "status": "draft",
        "requirement": "Enrol records offline.",
        "test": "Capture offline, then sync once.",
    }
    return valid | changes


def feature_map(*tickets: dict[str, object], **questions: bool) -> dict[str, object]:
    return {
        "questions": {
            name: {"text": f"What about {name}?", "answered": answered}
            for name, answered in questions.items()
        },
        "tickets": list(tickets),
    }


def problems_in(raw: object) -> list[str]:
    with pytest.raises(FeatureMapError) as caught:
        parse(raw)
    return caught.value.problems


def test_a_valid_ticket_is_read_with_its_optional_fields() -> None:
    raw = feature_map(
        ticket(questions=["Q1"], notes=["Use days present."], holds=["release"], priority=True),
        Q1=True,
    )

    [parsed] = parse(raw).tickets

    assert parsed.id == "FR-01"
    assert parsed.risk is Risk.MEDIUM
    assert parsed.status is Status.DRAFT
    assert parsed.questions == ("Q1",)
    assert parsed.notes == ("Use days present.",)
    assert parsed.holds == (Hold.RELEASE,)
    assert parsed.priority is True


def test_every_problem_is_reported_together() -> None:
    broken = ticket(risk="severe", colour="red")
    del broken["title"]

    problems = problems_in(feature_map(broken))

    assert problems == [
        "FR-01: 'title' is missing",
        "FR-01: 'colour' is not a known key",
        "FR-01: 'risk' is 'severe'; it must be one of: high, medium, low",
    ]


@pytest.mark.parametrize("ticket_id", ["FR-1", "fr-01", "FR01", "XX-01", "FR-0A"])
def test_a_ticket_id_must_have_a_known_prefix_and_two_digits(ticket_id: str) -> None:
    problems = problems_in(feature_map(ticket(id=ticket_id)))

    assert len(problems) == 1
    assert "does not match" in problems[0]


def test_a_ticket_id_may_appear_only_once() -> None:
    problems = problems_in(feature_map(ticket(), ticket(title="Again")))

    assert problems == ["FR-01: appears 2 times"]


def test_a_ticket_may_link_only_to_a_defined_question() -> None:
    problems = problems_in(feature_map(ticket(questions=["Q9"])))

    assert problems == ["FR-01: question 'Q9' is not defined"]


def test_an_unknown_top_level_key_is_a_problem() -> None:
    raw = feature_map(ticket()) | {"ticket": []}

    assert problems_in(raw) == ["'ticket' is not a known top-level key"]


@pytest.mark.parametrize("raw", [None, [], "tickets"])
def test_the_file_must_be_a_mapping(raw: object) -> None:
    assert problems_in(raw) == ["the file must be a mapping with 'questions' and 'tickets'"]


@pytest.mark.parametrize(
    ("changes", "answered", "buildable"),
    [
        ({"status": "ready"}, True, True),
        ({"status": "draft"}, True, False),
        ({"status": "ready"}, False, False),
        ({"status": "ready", "holds": ["build"]}, True, False),
        ({"status": "ready", "holds": ["release"]}, True, True),
    ],
)
def test_a_ticket_is_buildable_only_when_ready_unblocked_and_not_held(
    changes: dict[str, object], *, answered: bool, buildable: bool
) -> None:
    loaded = parse(feature_map(ticket(questions=["Q1"], **changes), Q1=answered))

    assert loaded.is_buildable(loaded.tickets[0]) is buildable


def test_invalid_yaml_is_reported_as_a_problem(tmp_path: Path) -> None:
    path = tmp_path / "features.yaml"
    path.write_text("tickets: [unclosed", encoding="utf-8")

    with pytest.raises(FeatureMapError, match="not valid YAML"):
        load(path)


def test_the_repository_map_loads_without_problems() -> None:
    loaded = load(REPOSITORY_MAP)

    assert [ticket.id for ticket in loaded.tickets][:3] == ["ENG-01", "ENG-02", "ENG-03"]
