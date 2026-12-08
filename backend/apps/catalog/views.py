from typing import TYPE_CHECKING, Any

from django.db import transaction
from django.db.models import BooleanField, ExpressionWrapper, Q, QuerySet
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, serializers
from rest_framework.permissions import SAFE_METHODS, AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Category, Group, Product, ProductPhoto
from apps.catalog.serializers import (
    CategorySerializer,
    GroupSerializer,
    ProductPhotoMoveSerializer,
    ProductPhotoSerializer,
    ProductSerializer,
    ShelfQuerySerializer,
)
from apps.pictures import CARD_EDGE, PAGE_EDGE, ROUND_EDGE
from apps.store.models import StoreSettings

if TYPE_CHECKING:
    from collections.abc import Sequence

    from rest_framework.permissions import BasePermission
    from rest_framework.request import Request


def shelf() -> QuerySet[Product]:
    return (
        Product.objects.annotate(
            out_of_stock=ExpressionWrapper(Q(stock_level=0), output_field=BooleanField())
        )
        .order_by("out_of_stock", "name", "size", "pk")
        .prefetch_related("extra_photos")
    )


class CategoryList(generics.ListCreateAPIView[Category]):
    """Every category to anyone; staff also add one (FR-13's dashboard section)."""

    serializer_class = CategorySerializer
    queryset = Category.objects.all()
    filter_backends = ()

    def get_permissions(self) -> Sequence[BasePermission]:
        return [AllowAny() if self.request.method in SAFE_METHODS else IsAdminUser()]

    def get_serializer_context(self) -> dict[str, Any]:
        return {**super().get_serializer_context(), "photo_edge": ROUND_EDGE}


class CategoryDetail(generics.RetrieveUpdateDestroyAPIView[Category]):
    """Staff change or remove a category (FR-13's dashboard section)."""

    serializer_class = CategorySerializer
    queryset = Category.objects.all()
    permission_classes = (IsAdminUser,)
    filter_backends = ()
    # No PUT: a change names only what it changes.
    http_method_names = ("get", "head", "options", "patch", "delete")

    def get_serializer_context(self) -> dict[str, Any]:
        return {**super().get_serializer_context(), "photo_edge": ROUND_EDGE}


class GroupList(generics.ListCreateAPIView[Group]):
    """A category's own groups to anyone; staff also add one (FR-18's dashboard section)."""

    serializer_class = GroupSerializer
    queryset = Group.objects.none()
    filter_backends = ()

    def get_permissions(self) -> Sequence[BasePermission]:
        return [AllowAny() if self.request.method in SAFE_METHODS else IsAdminUser()]

    def get_queryset(self) -> QuerySet[Group]:
        return Group.objects.filter(category_id=self.kwargs["category_pk"])

    def get_serializer_context(self) -> dict[str, Any]:
        return {**super().get_serializer_context(), "category_id": self.kwargs["category_pk"]}

    def perform_create(self, serializer: serializers.BaseSerializer[Group]) -> None:
        serializer.save(category_id=self.kwargs["category_pk"])


class GroupDetail(generics.RetrieveUpdateDestroyAPIView[Group]):
    """Staff change or remove one of a category's groups (FR-18's dashboard section)."""

    serializer_class = GroupSerializer
    permission_classes = (IsAdminUser,)
    filter_backends = ()
    # No PUT: a change names only what it changes.
    http_method_names = ("get", "head", "options", "patch", "delete")

    def get_queryset(self) -> QuerySet[Group]:
        return Group.objects.filter(category_id=self.kwargs["category_pk"])

    def get_serializer_context(self) -> dict[str, Any]:
        return {**super().get_serializer_context(), "category_id": self.kwargs["category_pk"]}

    def perform_destroy(self, instance: Group) -> None:
        try:
            instance.delete()
        except ProtectedError as error:
            message = "A group a product uses cannot be deleted."
            raise serializers.ValidationError(message) from error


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


class ProductPhotoList(generics.ListCreateAPIView[ProductPhoto]):
    """Staff add extra photos to a product's form and see them in order (FR-17)."""

    serializer_class = ProductPhotoSerializer
    permission_classes = (IsAdminUser,)
    filter_backends = ()
    queryset = ProductPhoto.objects.none()

    def get_queryset(self) -> QuerySet[ProductPhoto]:
        return ProductPhoto.objects.filter(product_id=self.kwargs["pk"])

    def get_serializer_context(self) -> dict[str, Any]:
        product = get_object_or_404(Product, pk=self.kwargs["pk"])
        return {**super().get_serializer_context(), "product": product}


class ProductPhotoDetail(generics.RetrieveDestroyAPIView[ProductPhoto]):
    serializer_class = ProductPhotoSerializer
    permission_classes = (IsAdminUser,)
    filter_backends = ()

    def get_queryset(self) -> QuerySet[ProductPhoto]:
        return ProductPhoto.objects.filter(product_id=self.kwargs["product_pk"])

    def perform_destroy(self, instance: ProductPhoto) -> None:
        product_id, position = instance.product_id, instance.position
        instance.delete()
        # Closes the gap so position stays a dense run from 0.
        later = ProductPhoto.objects.filter(product_id=product_id, position__gt=position)
        for photo in later:
            photo.position -= 1
            photo.save(update_fields=["position"])


class ProductPhotoMove(APIView):
    """Swaps an extra photo with its neighbour above or below (FR-17)."""

    permission_classes = (IsAdminUser,)

    @extend_schema(request=ProductPhotoMoveSerializer, responses=ProductPhotoSerializer(many=True))
    def patch(self, request: Request, pk: str, product_pk: str) -> Response:
        photo = get_object_or_404(ProductPhoto, pk=pk, product_id=product_pk)
        serializer = ProductPhotoMoveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        step = 1 if serializer.validated_data["direction"] == "down" else -1
        neighbour = ProductPhoto.objects.filter(
            product_id=photo.product_id, position=photo.position + step
        ).first()
        if neighbour is not None:
            with transaction.atomic():
                photo_position, neighbour_position = photo.position, neighbour.position
                neighbour.position = -1
                neighbour.save(update_fields=["position"])
                photo.position = neighbour_position
                photo.save(update_fields=["position"])
                neighbour.position = photo_position
                neighbour.save(update_fields=["position"])
        ordered = ProductPhoto.objects.filter(product_id=photo.product_id)
        return Response(ProductPhotoSerializer(ordered, many=True).data)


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
