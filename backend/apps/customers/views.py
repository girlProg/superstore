from typing import TYPE_CHECKING

from django.middleware.csrf import get_token
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.basket.serializers import BasketRequestSerializer
from apps.customers.auth import (
    IsCustomerAuthenticated,
    get_current_customer,
    log_in_customer,
    log_out_customer,
)
from apps.customers.contacts import normalise_contact
from apps.customers.models import Address, CustomerBasket
from apps.customers.serializers import (
    AddressSerializer,
    ContactSerializer,
    CustomerBasketSerializer,
    CustomerSessionSerializer,
    MessageSerializer,
    VerifyCodeSerializer,
)
from apps.customers.services import SENT_DETAIL, request_code, verify_code

if TYPE_CHECKING:
    from django.db.models import QuerySet
    from rest_framework.request import Request
    from rest_framework.serializers import BaseSerializer


class RequestCodeView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(request=ContactSerializer, responses=MessageSerializer)
    def post(self, request: Request) -> Response:
        contact_in = ContactSerializer(data=request.data)
        contact_in.is_valid(raise_exception=True)
        contact_type, contact = normalise_contact(contact_in.validated_data["contact"])
        request_code(contact_type, contact)
        return Response(MessageSerializer({"detail": SENT_DETAIL}).data)


class VerifyCodeView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(request=VerifyCodeSerializer, responses=CustomerSessionSerializer)
    def post(self, request: Request) -> Response:
        verify_in = VerifyCodeSerializer(data=request.data)
        verify_in.is_valid(raise_exception=True)
        contact_type, contact = normalise_contact(verify_in.validated_data["contact"])
        customer = verify_code(contact_type, contact, verify_in.validated_data["code"])
        log_in_customer(request, customer)
        session = {"signed_in": True, "contact": contact}
        return Response(CustomerSessionSerializer(session).data)


class SignOutView(APIView):
    permission_classes = (IsCustomerAuthenticated,)

    @extend_schema(request=None, responses=None)
    def post(self, request: Request) -> Response:
        log_out_customer(request)
        return Response(status=204)


class SessionView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(responses=CustomerSessionSerializer)
    def get(self, request: Request) -> Response:
        # Every screen reads this first (as accounts' session does), so the CSRF
        # cookie a later write needs is already there before a customer signs in.
        get_token(request)
        customer = get_current_customer(request)
        contact = (customer.email or customer.phone) if customer is not None else None
        session = {"signed_in": customer is not None, "contact": contact}
        return Response(CustomerSessionSerializer(session).data)


class AddressListCreateView(generics.ListCreateAPIView[Address]):
    permission_classes = (IsCustomerAuthenticated,)
    serializer_class = AddressSerializer
    filter_backends = ()

    def get_queryset(self) -> QuerySet[Address]:
        return Address.objects.filter(customer=self.request.customer)  # type: ignore[attr-defined]

    def perform_create(self, serializer: BaseSerializer[Address]) -> None:
        serializer.save(customer=self.request.customer)  # type: ignore[attr-defined]


class AddressDetailView(generics.RetrieveUpdateDestroyAPIView[Address]):
    permission_classes = (IsCustomerAuthenticated,)
    serializer_class = AddressSerializer
    filter_backends = ()
    http_method_names = ("get", "head", "options", "patch", "delete")

    def get_queryset(self) -> QuerySet[Address]:
        return Address.objects.filter(customer=self.request.customer)  # type: ignore[attr-defined]


class CustomerBasketView(APIView):
    """The account's saved basket.

    Where a signed-in customer's phone-held basket (FR-04) lands at sign-in, and
    what another of their devices reads back.
    """

    permission_classes = (IsCustomerAuthenticated,)

    @extend_schema(responses=CustomerBasketSerializer)
    def get(self, request: Request) -> Response:
        basket = CustomerBasket.objects.filter(customer=request.customer).first()  # type: ignore[attr-defined]
        items = basket.items if basket is not None else []
        return Response(CustomerBasketSerializer({"items": items}).data)

    @extend_schema(request=BasketRequestSerializer, responses=CustomerBasketSerializer)
    def put(self, request: Request) -> Response:
        held = BasketRequestSerializer(data=request.data)
        held.is_valid(raise_exception=True)
        items = [
            {
                "product": str(entry["product"].pk),
                "quantity": entry["quantity"],
                "missing_item_choice": entry["missing_item_choice"],
            }
            for entry in held.validated_data["items"]
        ]
        CustomerBasket.objects.update_or_create(
            customer=request.customer,  # type: ignore[attr-defined]
            defaults={"items": items},
        )
        return Response(CustomerBasketSerializer({"items": items}).data)
