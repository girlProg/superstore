from typing import Any

from django.db.models import BooleanField, ExpressionWrapper, Q, QuerySet
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny

from apps.catalog.models import Category, Group, Product
from apps.catalog.serializers import (
    CategorySerializer,
    GroupSerializer,
    ProductSerializer,
    ShelfQuerySerializer,
)
from apps.pictures import CARD_EDGE, PAGE_EDGE
from apps.store.models import StoreSettings


def shelf() -> QuerySet[Product]:
    return Product.objects.annotate(
        out_of_stock=ExpressionWrapper(Q(stock_level=0), output_field=BooleanField())
    ).order_by("out_of_stock", "name", "size", "pk")


class CategoryList(generics.ListAPIView[Category]):
    permission_classes = (AllowAny,)
    serializer_class = CategorySerializer
    queryset = Category.objects.all()


class GroupList(generics.ListAPIView[Group]):
    """Every group, inside every category: FR-18 puts them inside a category."""

    permission_classes = (AllowAny,)
    serializer_class = GroupSerializer
    queryset = Group.objects.all()


@extend_schema(parameters=[ShelfQuerySerializer])
class ProductList(generics.ListAPIView[Product]):
    permission_classes = (AllowAny,)
    serializer_class = ProductSerializer
    filter_backends = ()

    def get_queryset(self) -> QuerySet[Product]:
        query = ShelfQuerySerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        products = shelf()
        if "category" in query.validated_data:
            products = products.filter(category_id=query.validated_data["category"])
        if "search" in query.validated_data:
            products = products.filter(name__icontains=query.validated_data["search"])
        return products

    def get_serializer_context(self) -> dict[str, Any]:
        return {**super().get_serializer_context(), "photo_edge": CARD_EDGE}


class ProductDetail(generics.RetrieveAPIView[Product]):
    permission_classes = (AllowAny,)
    serializer_class = ProductSerializer
    filter_backends = ()

    def get_queryset(self) -> QuerySet[Product]:
        return shelf()

    def get_serializer_context(self) -> dict[str, Any]:
        return {**super().get_serializer_context(), "photo_edge": PAGE_EDGE}


class SimilarProductList(generics.ListAPIView[Product]):
    """Other products from the product's category, as many as the store settings say."""

    permission_classes = (AllowAny,)
    serializer_class = ProductSerializer
    filter_backends = ()

    def get_queryset(self) -> QuerySet[Product]:
        product = get_object_or_404(Product, pk=self.kwargs["pk"])
        store = StoreSettings.objects.first() or StoreSettings()
        return (
            shelf()
            .filter(category_id=product.category_id)
            .exclude(pk=product.pk)[: store.similar_products]
        )

    def get_serializer_context(self) -> dict[str, Any]:
        return {**super().get_serializer_context(), "photo_edge": CARD_EDGE}
