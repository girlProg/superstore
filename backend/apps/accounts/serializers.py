from typing import Any

from rest_framework import serializers

from apps.accounts.contacts import parse_contact
from apps.accounts.models import Address
from apps.basket.serializers import MISSING_ITEM_CHOICES, BasketRequestSerializer


class SessionSerializer(serializers.Serializer[Any]):
    is_staff = serializers.BooleanField()
    is_signed_in = serializers.BooleanField()
    csrf_token = serializers.CharField()


class MessageSerializer(serializers.Serializer[Any]):
    detail = serializers.CharField()


def _one_contact(attrs: dict[str, Any]) -> dict[str, str]:
    email, phone = attrs.get("email"), attrs.get("phone")
    if bool(email) == bool(phone):
        message = "Give exactly one of email or phone."
        raise serializers.ValidationError(message)
    kind, value = parse_contact(str(email or phone))
    return {kind: value}


class ContactSerializer(serializers.Serializer[Any]):
    """Exactly one of email or phone: the address a code is sent to."""

    email = serializers.CharField(required=False, allow_blank=True)
    phone = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        return _one_contact(attrs)


class SignInSerializer(serializers.Serializer[Any]):
    email = serializers.CharField(required=False, allow_blank=True)
    phone = serializers.CharField(required=False, allow_blank=True)
    code = serializers.RegexField(r"^\d{6}$")
    basket = BasketRequestSerializer(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        return {**attrs, **_one_contact(attrs)}


class SavedAddressSerializer(serializers.ModelSerializer[Address]):
    class Meta:
        model = Address
        fields = ("id", "street_address", "area", "landmark")
        read_only_fields = ("id",)


class AddressListSerializer(serializers.Serializer[Any]):
    addresses = SavedAddressSerializer(many=True)


class AccountBasketItemSerializer(serializers.Serializer[Any]):
    product = serializers.UUIDField(source="product.pk")
    name = serializers.CharField(source="product.name")
    size = serializers.CharField(source="product.size")
    price = serializers.DecimalField(source="product.price", max_digits=12, decimal_places=2)
    quantity = serializers.IntegerField()
    missing_item_choice = serializers.ChoiceField(choices=MISSING_ITEM_CHOICES)


class AccountBasketSerializer(serializers.Serializer[Any]):
    items = AccountBasketItemSerializer(many=True)
    subtotal = serializers.DecimalField(max_digits=14, decimal_places=2)
