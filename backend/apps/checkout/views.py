from typing import TYPE_CHECKING, Any

from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.checkout import paystack, services
from apps.checkout.models import Order, OrderStatus
from apps.checkout.serializers import (
    CheckoutSerializer,
    MarkItemAvailableSerializer,
    OrderSerializer,
)

if TYPE_CHECKING:
    from django.db.models import QuerySet
    from rest_framework.request import Request


def _base_url(request: Request) -> str:
    return f"{request.scheme}://{request.get_host()}"


class CheckoutView(APIView):
    """Turns a priced basket into an order: the Go to checkout button's endpoint."""

    permission_classes = (AllowAny,)

    @extend_schema(request=CheckoutSerializer, responses=OrderSerializer)
    def post(self, request: Request) -> Response:
        asked = CheckoutSerializer(data=request.data)
        asked.is_valid(raise_exception=True)
        try:
            order = services.create_order(asked.validated_data, base_url=_base_url(request))
        except services.CheckoutError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class OrderDetailView(generics.RetrieveAPIView[Order]):
    """An order's private page: reached only by knowing its unguessable id."""

    permission_classes = (AllowAny,)
    serializer_class = OrderSerializer
    queryset = Order.objects.prefetch_related("items")
    lookup_field = "id"


class OrderListView(generics.ListAPIView[Order]):
    """The dashboard's list of orders, for staff to act on."""

    permission_classes = (IsAdminUser,)
    serializer_class = OrderSerializer
    filter_backends = ()

    def get_queryset(self) -> QuerySet[Order]:
        queryset = Order.objects.prefetch_related("items")
        order_status = self.request.query_params.get("status")
        return queryset.filter(status=order_status) if order_status else queryset


class MarkOrderItemView(APIView):
    """Staff mark one item of a Confirm first order available or missing."""

    permission_classes = (IsAdminUser,)

    @extend_schema(request=MarkItemAvailableSerializer, responses=OrderSerializer)
    def patch(self, request: Request, order_id: str, item_id: str) -> Response:
        order = get_object_or_404(Order, pk=order_id)
        if order.status != OrderStatus.AWAITING_CONFIRMATION:
            detail = "This order's items can no longer be marked."
            return Response({"detail": detail}, status=status.HTTP_400_BAD_REQUEST)
        item = get_object_or_404(order.items, pk=item_id)
        asked = MarkItemAvailableSerializer(data=request.data)
        asked.is_valid(raise_exception=True)
        item.is_available = asked.validated_data["is_available"]
        item.save(update_fields=["is_available"])
        return Response(OrderSerializer(order).data)


class ConfirmOrderView(APIView):
    """Staff confirm a Confirm first order once every item has been marked."""

    permission_classes = (IsAdminUser,)

    @extend_schema(request=None, responses=OrderSerializer)
    def post(self, request: Request, order_id: str) -> Response:
        order = get_object_or_404(Order, pk=order_id)
        try:
            services.confirm_order(order, base_url=_base_url(request))
        except services.CheckoutError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(OrderSerializer(order).data)


class MarkTransferReceivedView(APIView):
    """Staff mark a bank transfer as received against an order."""

    permission_classes = (IsAdminUser,)

    @extend_schema(request=None, responses=OrderSerializer)
    def post(self, _request: Request, order_id: str) -> Response:
        order = get_object_or_404(Order, pk=order_id)
        try:
            services.mark_transfer_received(order)
        except services.CheckoutError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(OrderSerializer(order).data)


class PaystackCallbackView(APIView):
    """Where Paystack sends the customer's browser back after they pay or cancel."""

    permission_classes = (AllowAny,)

    @extend_schema(exclude=True)  # a redirect, not a page the frontend ever calls itself
    def get(self, request: Request) -> HttpResponseRedirect:
        reference = request.query_params.get("reference", "")
        order = services.verify_and_mark_paid(reference)
        destination = f"{_base_url(request)}/orders/{order.id}/" if order else _base_url(request)
        return HttpResponseRedirect(destination)


class PaystackWebhookView(APIView):
    """Paystack's own notice that a transaction finished. Checked by its signature."""

    permission_classes = (AllowAny,)
    authentication_classes = ()

    @extend_schema(exclude=True)  # called by Paystack itself, never by the frontend
    def post(self, request: Request) -> Response:
        signature = request.headers.get("x-paystack-signature", "")
        if not paystack.signature_is_valid(body=request.body, signature=signature):
            return Response(status=status.HTTP_401_UNAUTHORIZED)
        event: dict[str, Any] = request.data  # type: ignore[assignment]
        if event.get("event") == "charge.success":
            services.verify_and_mark_paid(event["data"]["reference"])
        return Response(status=status.HTTP_200_OK)
