from typing import Any

from rest_framework import serializers

from apps.basket.serializers import MISSING_ITEM_CHOICES
from apps.customers.models import Address


class ContactSerializer(serializers.Serializer[Any]):
    contact = serializers.CharField()


class VerifyCodeSerializer(serializers.Serializer[Any]):
    contact = serializers.CharField()
    code = serializers.CharField(min_length=6, max_length=6)


class MessageSerializer(serializers.Serializer[Any]):
    detail = serializers.CharField()


class CustomerSessionSerializer(serializers.Serializer[Any]):
    signed_in = serializers.BooleanField()
    contact = serializers.CharField(allow_null=True)


class AddressSerializer(serializers.ModelSerializer[Address]):
    class Meta:
        model = Address
        fields = ("id", "street_address", "area", "landmark", "created_at")
        read_only_fields = ("id", "created_at")


class CustomerBasketItemSerializer(serializers.Serializer[Any]):
    """One saved item, as stored: an id to re-price, never a price (FR-04's rule)."""

    product = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1)
    missing_item_choice = serializers.ChoiceField(choices=MISSING_ITEM_CHOICES)


class CustomerBasketSerializer(serializers.Serializer[Any]):
    items = CustomerBasketItemSerializer(many=True)
