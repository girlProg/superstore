from typing import TYPE_CHECKING

from django.contrib.auth.base_user import BaseUserManager

if TYPE_CHECKING:
    from apps.accounts.models import User


def normalise_email(email: str | None) -> str:
    """Return the one spelling an address is stored and looked up under.

    Mail is case-insensitive in practice, and a capital letter or a trailing
    space typed into a form must not create an account nobody can sign in to.
    """
    return (email or "").strip().lower()


class UserManager(BaseUserManager["User"]):
    def create_user(self, email: str, full_name: str, password: str | None = None) -> User:
        return self._create(email, full_name, password, is_superuser=False)

    def create_superuser(self, email: str, full_name: str, password: str | None = None) -> User:
        return self._create(email, full_name, password, is_superuser=True)

    def get_by_natural_key(self, username: str | None) -> User:
        return self.get(email=normalise_email(username))

    def _create(
        self, email: str, full_name: str, password: str | None, *, is_superuser: bool
    ) -> User:
        user = self.model(
            email=normalise_email(email), full_name=full_name, is_superuser=is_superuser
        )
        user.set_password(password)
        user.full_clean()
        user.save()
        return user
