from decimal import Decimal
from typing import TYPE_CHECKING, Any

from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.basket.serializers import BasketRequestSerializer, BasketSerializer

if TYPE_CHECKING:
    from rest_framework.request import Request


class BasketView(APIView):
    """Prices a basket the phone holds. The server keeps no basket of its own."""

    permission_classes = (AllowAny,)

    @extend_schema(request=BasketRequestSerializer, responses=BasketSerializer)
    def post(self, request: Request) -> Response:
        held = BasketRequestSerializer(data=request.data)
        held.is_valid(raise_exception=True)
        lines: list[dict[str, Any]] = [
            {
                "product": entry["product"],
                "quantity": entry["quantity"],
                "missing_item_choice": entry["missing_item_choice"],
            }
            for entry in held.validated_data["items"]
        ]
        subtotal = sum(
            (line["product"].price * line["quantity"] for line in lines), start=Decimal(0)
        )
        basket = BasketSerializer({"items": lines, "subtotal": subtotal})
        return Response(basket.data)
