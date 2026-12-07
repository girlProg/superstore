from typing import TYPE_CHECKING

from rest_framework import generics
from rest_framework.permissions import SAFE_METHODS, AllowAny, BasePermission, IsAdminUser

from apps.store.models import StoreSettings
from apps.store.serializers import StoreSerializer

if TYPE_CHECKING:
    from collections.abc import Sequence


class StoreView(generics.RetrieveUpdateAPIView[StoreSettings]):
    """The store settings: anyone reads them, staff change them."""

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
