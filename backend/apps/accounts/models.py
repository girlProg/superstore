import uuid
from typing import ClassVar

from django.contrib.auth.base_user import AbstractBaseUser
from django.db import models

from apps.accounts.managers import UserManager, normalise_email


class User(AbstractBaseUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid7, editable=False)
    email = models.EmailField(unique=True)
    full_name = models.CharField(max_length=255)
    is_active = models.BooleanField(default=True)
    is_superuser = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = ["full_name"]

    def __str__(self) -> str:
        return self.email

    @property
    def is_staff(self) -> bool:
        return self.is_superuser

    def clean(self) -> None:
        super().clean()
        self.email = normalise_email(self.email)

    # Roles and permission levels arrive with FR-25. Until then every
    # permission question has one answer: an active superuser may.
    def has_perm(self, *_args: object, **_kwargs: object) -> bool:
        return self.is_active and self.is_superuser

    def has_module_perms(self, *_args: object, **_kwargs: object) -> bool:
        return self.is_active and self.is_superuser
