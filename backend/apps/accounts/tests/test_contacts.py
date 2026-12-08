import pytest
from rest_framework.exceptions import ValidationError

from apps.accounts.contacts import parse_contact


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Amina@Example.TEST", ("email", "amina@example.test")),
        (" amina@example.test ", ("email", "amina@example.test")),
        ("08012345678", ("phone", "+2348012345678")),
        ("2348012345678", ("phone", "+2348012345678")),
        ("+2348012345678", ("phone", "+2348012345678")),
        ("0801 234 5678", ("phone", "+2348012345678")),
    ],
)
def test_a_contact_is_told_apart_and_settled_on_one_spelling(
    raw: str, expected: tuple[str, str]
) -> None:
    assert parse_contact(raw) == expected


@pytest.mark.parametrize("raw", ["not an address", "@example.test", "123", ""])
def test_a_contact_that_is_neither_is_refused(raw: str) -> None:
    with pytest.raises(ValidationError):
        parse_contact(raw)
