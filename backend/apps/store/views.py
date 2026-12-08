from typing import TYPE_CHECKING

from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import generics
from rest_framework.permissions import SAFE_METHODS, AllowAny, BasePermission, IsAdminUser

from apps.store.models import StoreSettings
from apps.store.serializers import StoreSerializer

if TYPE_CHECKING:
    from collections.abc import Sequence


# Every screen reads this first, so the cookie it sets here is already there for the
# first write a signed-in visitor makes, such as pricing a basket (FR-04).
@method_decorator(ensure_csrf_cookie, name="dispatch")
class StoreView(generics.RetrieveUpdateAPIView[StoreSettings]):
    serializer_class = StoreSerializer
    filter_backends = ()
    # No PUT: a change names only what it changes. No DELETE or POST: there is one row.
    http_method_names = ("get", "head", "options", "patch")

    def get_permissions(self) -> Sequence[BasePermission]:
        return [AllowAny() if self.request.method in SAFE_METHODS else IsAdminUser()]

    def get_object(self) -> StoreSettings:
        if self.request.method == "PATCH":
            return StoreSettings.objects.get_or_create(only=True)[0]
        # Reading writes nothing: before the first change, the defaults answer.
        return StoreSettings.objects.first() or StoreSettings()
