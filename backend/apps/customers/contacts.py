"""Tell an email address from a phone number, and settle on one spelling for each.

A phone number is stored as Nigeria's +234 form, since Termii's DND route is Nigeria
only; a local 0-leading number is converted, anything already in +234 form is kept.
"""

import re

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from rest_framework.exceptions import ValidationError

from apps.customers.models import ContactType

_PHONE = re.compile(r"^\+?\d{7,15}$")


def normalise_contact(raw: str) -> tuple[ContactType, str]:
    value = raw.strip()
    if "@" in value:
        try:
            validate_email(value)
        except DjangoValidationError as error:
            message = "Enter a valid email address or phone number."
            raise ValidationError(message) from error
        return ContactType.EMAIL, value.lower()

    digits = re.sub(r"[\s-]", "", value)
    if not _PHONE.fullmatch(digits):
        message = "Enter a valid email address or phone number."
        raise ValidationError(message)
    return ContactType.PHONE, _to_nigerian_e164(digits)


def _to_nigerian_e164(digits: str) -> str:
    if digits.startswith("+"):
        return digits
    if digits.startswith("0"):
        return "+234" + digits[1:]
    if digits.startswith("234"):
        return "+" + digits
    return "+234" + digits
