import factory
from django.contrib.auth.hashers import make_password
from factory.django import DjangoModelFactory

from apps.accounts.models import User


class UserFactory(DjangoModelFactory[User]):
    class Meta:
        model = User

    email = factory.Sequence(lambda n: f"user{n}@example.test")
    full_name = factory.Sequence(lambda n: f"Generated User {n}")
    password = factory.LazyFunction(lambda: make_password("a-generated-passphrase-91"))


class SuperuserFactory(UserFactory):
    is_superuser = True
