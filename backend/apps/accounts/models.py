import uuid
from typing import ClassVar

from django.contrib.auth.base_user import AbstractBaseUser
from django.db import models
from django.db.models import Q

from apps.accounts.managers import UserManager, normalise_email


class User(AbstractBaseUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    # Staff sign in with a password and always have an email. A customer has
    # no password and signs in with a one-time code to whichever of email or
    # phone they gave; either may be unset, but never both (see the
    # constraint below).
    email = models.EmailField(unique=True, null=True, blank=True)
    phone = models.CharField(max_length=20, unique=True, null=True, blank=True)
    full_name = models.CharField(max_length=255)
    is_active = models.BooleanField(default=True)
    is_superuser = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = ["full_name"]

    class Meta:
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=Q(email__isnull=False) | Q(phone__isnull=False),
                name="user_has_email_or_phone",
            )
        ]

    def __str__(self) -> str:
        return self.email or self.phone or str(self.pk)

    @property
    def is_staff(self) -> bool:
        return self.is_superuser

    def clean(self) -> None:
        super().clean()
        if self.email:
            self.email = normalise_email(self.email)

    # Roles and permission levels arrive with FR-25. Until then every
    # permission question has one answer: an active superuser may.
    def has_perm(self, *_args: object, **_kwargs: object) -> bool:
        return self.is_active and self.is_superuser

    def has_module_perms(self, *_args: object, **_kwargs: object) -> bool:
        return self.is_active and self.is_superuser


class SignInCode(models.Model):
    """A one-time code issued to an email address or a phone number.

    Exactly one of email/phone is set, matching whichever the customer gave.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    email = models.EmailField(null=True, blank=True)  # noqa: DJ001
    phone = models.CharField(max_length=20, null=True, blank=True)  # noqa: DJ001
    hashed_code = models.CharField(max_length=128)
    wrong_tries = models.PositiveSmallIntegerField(default=0)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes: ClassVar[list[models.Index]] = [
            models.Index(fields=["email", "created_at"]),
            models.Index(fields=["phone", "created_at"]),
        ]
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.CheckConstraint(
                condition=Q(email__isnull=False) | Q(phone__isnull=False),
                name="signincode_has_email_or_phone",
            )
        ]

    def __str__(self) -> str:
        return f"code for {self.email or self.phone}"


class Address(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name="addresses")
    street_address = models.CharField(max_length=255)
    area = models.CharField(max_length=255)
    landmark = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering: ClassVar[list[str]] = ["created_at"]

    def __str__(self) -> str:
        return f"{self.street_address}, {self.area}"


class AccountBasket(models.Model):
    """The basket a customer last sent while signing in, from any device.

    Raw, unpriced items, in test_fr04_basket.py's input shape; priced from the
    shelf when read back, the way the phone-held basket is.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    customer = models.OneToOneField(User, on_delete=models.CASCADE, related_name="basket")
    items = models.JSONField(default=list)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return f"basket for {self.customer}"
