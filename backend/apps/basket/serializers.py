from typing import Any

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.catalog.models import Product
from apps.pictures import CARD_EDGE, small_copy_url

# The shop's three choices, in the order they are offered.
MISSING_ITEM_CHOICES = ("swap", "refund", "ask")


class BasketItemInputSerializer(serializers.Serializer[Any]):
    """One item as the phone sends it: what to price, not what it costs."""

    product = serializers.PrimaryKeyRelatedField(queryset=Product.objects.all())
    quantity = serializers.IntegerField(min_value=1)
    missing_item_choice = serializers.ChoiceField(choices=MISSING_ITEM_CHOICES)


class BasketRequestSerializer(serializers.Serializer[Any]):
    items = BasketItemInputSerializer(many=True)


class BasketLineSerializer(serializers.Serializer[Any]):
    """One priced item: the shelf's details, never what the phone sent for them."""

    product = serializers.UUIDField(source="product.pk")
    name = serializers.CharField(source="product.name")
    size = serializers.CharField(source="product.size")
    photo = serializers.SerializerMethodField()
    price = serializers.DecimalField(source="product.price", max_digits=12, decimal_places=2)
    quantity = serializers.IntegerField()
    missing_item_choice = serializers.ChoiceField(choices=MISSING_ITEM_CHOICES)

    @extend_schema_field({"type": "string", "nullable": True})
    def get_photo(self, line: dict[str, Any]) -> str | None:
        product: Product = line["product"]
        return small_copy_url(product.photo, CARD_EDGE)


class BasketSerializer(serializers.Serializer[Any]):
    items = BasketLineSerializer(many=True)
    subtotal = serializers.DecimalField(max_digits=14, decimal_places=2)
