"""The one-time-code sign-in: requesting a code, and verifying it.

Owner's decision 2026-12-08 (board/features.yaml, FR-03): six digits, ten
minutes, five wrong tries, rate limited per address or number, only a hash
stored, and signing in voids every other pending code for that address.
"""

import secrets
from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone
from rest_framework.exceptions import APIException

from apps.accounts.emails import send_code_email
from apps.accounts.models import SignInCode, User
from apps.accounts.termii import send_code_sms

CODE_LENGTH = 6
CODE_TTL = timedelta(minutes=10)
MAX_WRONG_TRIES = 5
MAX_CODES_PER_WINDOW = 3
RATE_LIMIT_WINDOW = timedelta(minutes=10)

SENT_DETAIL = "If that address or number has an account, a code was sent to it."


class RateLimited(APIException):
    status_code = 429
    default_detail = "Too many codes requested for that address. Try again later."
    default_code = "rate_limited"


class InvalidCode(APIException):
    status_code = 400
    default_detail = "That code is wrong, expired, or already used."
    default_code = "invalid_code"


def request_code(*, email: str | None = None, phone: str | None = None) -> None:
    window_start = timezone.now() - RATE_LIMIT_WINDOW
    recent = SignInCode.objects.filter(created_at__gte=window_start)
    recent = recent.filter(email=email) if email else recent.filter(phone=phone)
    if recent.count() >= MAX_CODES_PER_WINDOW:
        raise RateLimited

    _void_outstanding_codes(email=email, phone=phone)
    code = f"{secrets.randbelow(10**CODE_LENGTH):0{CODE_LENGTH}d}"
    SignInCode.objects.create(
        email=email,
        phone=phone,
        hashed_code=make_password(code),
        expires_at=timezone.now() + CODE_TTL,
    )
    if email:
        send_code_email(email, code)
    else:
        send_code_sms(phone, code)  # type: ignore[arg-type]


def verify_code(*, email: str | None = None, phone: str | None = None, code: str) -> User:
    lookup = {"email": email} if email else {"phone": phone}
    pending = (
        SignInCode.objects.filter(**lookup, consumed_at__isnull=True)
        .order_by("-created_at")
        .first()
    )
    if pending is None or pending.expires_at < timezone.now():
        raise InvalidCode
    if pending.wrong_tries >= MAX_WRONG_TRIES or not check_password(code, pending.hashed_code):
        SignInCode.objects.filter(pk=pending.pk).update(wrong_tries=pending.wrong_tries + 1)
        raise InvalidCode

    pending.consumed_at = timezone.now()
    pending.save(update_fields=["consumed_at"])
    _void_outstanding_codes(email=email, phone=phone)
    return User.objects.get_or_create_customer(email=email, phone=phone)


def _void_outstanding_codes(*, email: str | None, phone: str | None) -> None:
    lookup = {"email": email} if email else {"phone": phone}
    SignInCode.objects.filter(**lookup, consumed_at__isnull=True).update(consumed_at=timezone.now())
