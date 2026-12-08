from decimal import Decimal
from typing import TYPE_CHECKING, Any, cast

from django.contrib.auth import login, logout
from django.contrib.auth.views import redirect_to_login
from django.middleware.csrf import get_token
from django.urls import reverse
from drf_spectacular.utils import extend_schema
from rest_framework import generics
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import services
from apps.accounts.models import AccountBasket, Address, User
from apps.accounts.serializers import (
    AccountBasketSerializer,
    AddressListSerializer,
    ContactSerializer,
    MessageSerializer,
    SavedAddressSerializer,
    SessionSerializer,
    SignInSerializer,
)
from apps.catalog.models import Product

if TYPE_CHECKING:
    from django.http import HttpRequest, HttpResponseRedirect
    from rest_framework.request import Request
    from rest_framework.serializers import BaseSerializer

# The shop's address for the dashboard; the backend serves no page there.
DASHBOARD = "/dashboard"


class SessionView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(responses=SessionSerializer)
    def get(self, request: Request) -> Response:
        session = {
            "is_staff": request.user.is_staff,
            "is_signed_in": request.user.is_authenticated,
            "csrf_token": get_token(request),
        }
        return Response(SessionSerializer(session).data)


def sign_in(_request: HttpRequest) -> HttpResponseRedirect:
    """Send the visitor to the admin's sign-in, to come back to the dashboard.

    The admin's address is a setting, so the shop cannot link to it itself.
    """
    return redirect_to_login(DASHBOARD, reverse("admin:login"))


class RequestCodeView(APIView):
    """Send a one-time code to an email address or a phone number."""

    permission_classes = (AllowAny,)

    @extend_schema(request=ContactSerializer, responses=MessageSerializer)
    def post(self, request: Request) -> Response:
        given = ContactSerializer(data=request.data)
        given.is_valid(raise_exception=True)
        services.request_code(**given.validated_data)
        return Response({"detail": services.SENT_DETAIL})


class SignInView(APIView):
    """Verify a one-time code, signing the visitor in and making the account."""

    permission_classes = (AllowAny,)

    @extend_schema(request=SignInSerializer, responses=SessionSerializer)
    def post(self, request: Request) -> Response:
        given = SignInSerializer(data=request.data)
        given.is_valid(raise_exception=True)
        data = given.validated_data
        # Caught here, not let through to DRF's own handler: with
        # ATOMIC_REQUESTS, that handler marks the request's transaction for
        # rollback on any raised APIException, which would also undo the
        # wrong try services.verify_code just recorded.
        try:
            customer = services.verify_code(
                email=data.get("email"), phone=data.get("phone"), code=data["code"]
            )
        except services.InvalidCode as error:
            return Response({"detail": str(error)}, status=error.status_code)
        login(request, customer)
        held = data.get("basket")
        if held is not None:
            _save_account_basket(customer, held["items"])
        session = {
            "is_staff": customer.is_staff,
            "is_signed_in": True,
            "csrf_token": get_token(request),
        }
        return Response(SessionSerializer(session).data)


class SignOutView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(request=None, responses=None)
    def post(self, request: Request) -> Response:
        logout(request)
        return Response(status=204)


class AddressListCreateView(generics.ListCreateAPIView[Address]):
    serializer_class = SavedAddressSerializer
    permission_classes = (IsAuthenticated,)

    def get_queryset(self) -> Any:  # noqa: ANN401
        if getattr(self, "swagger_fake_view", False):
            return Address.objects.none()
        return Address.objects.filter(customer=cast("User", self.request.user))

    def perform_create(self, serializer: BaseSerializer[Address]) -> None:
        serializer.save(customer=cast("User", self.request.user))

    def list(self, request: Request, *args: Any, **kwargs: Any) -> Response:  # noqa: ANN401,ARG002
        addresses = self.get_queryset()
        body = AddressListSerializer({"addresses": addresses})
        return Response(body.data)


class AccountBasketView(APIView):
    """The basket last saved against the account by signing in with one."""

    permission_classes = (IsAuthenticated,)

    @extend_schema(responses=AccountBasketSerializer)
    def get(self, request: Request) -> Response:
        held = AccountBasket.objects.filter(customer=cast("User", request.user)).first()
        items = held.items if held is not None else []
        return Response(AccountBasketSerializer(_priced(items)).data)


def _save_account_basket(customer: User, items: list[dict[str, Any]]) -> None:
    raw = [
        {
            "product": str(item["product"].pk),
            "quantity": item["quantity"],
            "missing_item_choice": item["missing_item_choice"],
        }
        for item in items
    ]
    AccountBasket.objects.update_or_create(customer=customer, defaults={"items": raw})


def _priced(raw_items: list[dict[str, Any]]) -> dict[str, Any]:
    wanted = [item["product"] for item in raw_items]
    products = {str(product.pk): product for product in Product.objects.filter(pk__in=wanted)}
    lines = [
        {
            "product": products[item["product"]],
            "quantity": item["quantity"],
            "missing_item_choice": item["missing_item_choice"],
        }
        for item in raw_items
        if item["product"] in products
    ]
    subtotal = sum((line["product"].price * line["quantity"] for line in lines), start=Decimal(0))
    return {"items": lines, "subtotal": subtotal}
