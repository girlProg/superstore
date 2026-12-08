import pytest
from rest_framework.exceptions import ValidationError

from apps.customers.contacts import normalise_contact
from apps.customers.models import ContactType


def test_an_email_address_is_recognised_and_lower_cased() -> None:
    contact_type, contact = normalise_contact(" Shopper@Example.com ")

    assert (contact_type, contact) == (ContactType.EMAIL, "shopper@example.com")


def test_a_local_number_is_converted_to_nigerian_e164() -> None:
    contact_type, contact = normalise_contact("08012345678")

    assert (contact_type, contact) == (ContactType.PHONE, "+2348012345678")


def test_a_number_already_in_e164_form_is_kept() -> None:
    contact_type, contact = normalise_contact("+2348012345678")

    assert (contact_type, contact) == (ContactType.PHONE, "+2348012345678")


def test_a_number_with_spaces_and_dashes_is_cleaned_up() -> None:
    contact_type, contact = normalise_contact("0801-234 5678")

    assert (contact_type, contact) == (ContactType.PHONE, "+2348012345678")


def test_a_number_already_starting_with_the_country_code_is_kept() -> None:
    contact_type, contact = normalise_contact("2348012345678")

    assert (contact_type, contact) == (ContactType.PHONE, "+2348012345678")


def test_a_bare_local_number_gets_the_country_code_added() -> None:
    contact_type, contact = normalise_contact("8012345678")

    assert (contact_type, contact) == (ContactType.PHONE, "+2348012345678")


def test_a_malformed_email_is_refused() -> None:
    with pytest.raises(ValidationError):
        normalise_contact("not-an-email@")


def test_a_malformed_phone_number_is_refused() -> None:
    with pytest.raises(ValidationError):
        normalise_contact("123")
