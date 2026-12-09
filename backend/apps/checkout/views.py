from typing import TYPE_CHECKING, Any, cast

from django.db.models import Q
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.checkout import paystack, services, slots
from apps.checkout.models import Order
from apps.checkout.serializers import (
    CheckoutSerializer,
    DeliverySlotsResponseSerializer,
    OrderSerializer,
    OwnOrderListSerializer,
    StaffOrderItemsSerializer,
)

if TYPE_CHECKING:
    from rest_framework.request import Request

    from apps.accounts.models import User


class DeliverySlotsView(APIView):
    """The one-hour slots currently on offer: what checkout's own slot is checked against."""

    permission_classes = (AllowAny,)

    @extend_schema(responses=DeliverySlotsResponseSerializer)
    def get(self, _request: Request) -> Response:
        store = services.store_settings()
        offered = [slot.as_dict() for slot in slots.available_slots(store)]
        return Response({"slots": offered})


class CheckoutView(APIView):
    """Turns a priced basket into an order: the Go to checkout button's endpoint."""

    permission_classes = (AllowAny,)

    @extend_schema(request=CheckoutSerializer, responses=OrderSerializer)
    def post(self, request: Request) -> Response:
        asked = CheckoutSerializer(data=request.data, context={"store": services.store_settings()})
        asked.is_valid(raise_exception=True)
        try:
            order = services.create_order(asked.validated_data)
        except services.CheckoutError as error:
            return Response({"detail": str(error)}, status=status.HTTP_502_BAD_GATEWAY)
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class OrderDetailView(generics.RetrieveAPIView[Order]):
    """An order's private page: reached only by knowing its unguessable id."""

    permission_classes = (AllowAny,)
    serializer_class = OrderSerializer
    queryset = Order.objects.prefetch_related("items")
    lookup_field = "id"


class OrderListView(APIView):
    """The dashboard's list of orders for staff to act on.

    For a signed-in customer instead, their own past orders, including ones placed
    before they signed in under the same phone number or email address.
    """

    permission_classes = (IsAuthenticated,)

    @extend_schema(responses=OrderSerializer(many=True))
    def get(self, request: Request) -> Response:
        if request.user.is_staff:
            queryset = Order.objects.prefetch_related("items")
            order_status = request.query_params.get("status")
            orders = queryset.filter(status=order_status) if order_status else queryset
            return Response(OrderSerializer(orders, many=True).data)

        customer = cast("User", request.user)
        lookup = (
            Q(customer_email=customer.email) if customer.email else Q(customer_phone=customer.phone)
        )
        orders = Order.objects.filter(lookup)
        return Response(OwnOrderListSerializer({"orders": orders}).data)


class StaffOrderItemsView(APIView):
    """Staff mark a Confirm first order's items available or missing, one PATCH at a time."""

    permission_classes = (IsAdminUser,)

    @extend_schema(request=StaffOrderItemsSerializer, responses=OrderSerializer)
    def patch(self, request: Request, order_id: str) -> Response:
        order = get_object_or_404(Order, pk=order_id)
        asked = StaffOrderItemsSerializer(data=request.data)
        asked.is_valid(raise_exception=True)
        by_product = {
            line["product"].pk: line["available"] for line in asked.validated_data["items"]
        }
        for order_item in order.items.filter(product_id__in=by_product):
            order_item.available = by_product[order_item.product_id]
            order_item.save(update_fields=["available"])
        return Response(OrderSerializer(order).data)


class ConfirmOrderView(APIView):
    """Staff confirm a Confirm first order once every item has been marked."""

    permission_classes = (IsAdminUser,)

    @extend_schema(request=None, responses=OrderSerializer)
    def post(self, _request: Request, order_id: str) -> Response:
        order = get_object_or_404(Order, pk=order_id)
        try:
            services.confirm_order(order)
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


class PaystackWebhookView(APIView):
    """Paystack's own notice that a transaction finished. Checked by its signature."""

    permission_classes = (AllowAny,)
    authentication_classes = ()

    @extend_schema(exclude=True)  # called by Paystack itself, never by the frontend
    def post(self, request: Request) -> Response:
        signature = request.headers.get("x-paystack-signature", "")
        if not paystack.signature_is_valid(body=request.body, signature=signature):
            return Response(status=status.HTTP_400_BAD_REQUEST)
        event: dict[str, Any] = request.data  # type: ignore[assignment]
        if event.get("event") == "charge.success":
            services.verify_and_mark_paid(event["data"]["reference"])
        return Response(status=status.HTTP_200_OK)
