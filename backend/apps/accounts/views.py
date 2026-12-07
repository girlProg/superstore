"""What the dashboard needs to know about who is using it."""

from typing import TYPE_CHECKING

from django.contrib.auth.views import redirect_to_login
from django.middleware.csrf import get_token
from django.urls import reverse
from drf_spectacular.utils import extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.serializers import SessionSerializer

if TYPE_CHECKING:
    from django.http import HttpRequest, HttpResponseRedirect
    from rest_framework.request import Request

# The shop's address for the dashboard; the backend serves no page there.
DASHBOARD = "/dashboard"


class SessionView(APIView):
    permission_classes = (AllowAny,)

    @extend_schema(responses=SessionSerializer)
    def get(self, request: Request) -> Response:
        session = {"is_staff": request.user.is_staff, "csrf_token": get_token(request)}
        return Response(SessionSerializer(session).data)


def sign_in(_request: HttpRequest) -> HttpResponseRedirect:
    """Send the visitor to the admin's sign-in, to come back to the dashboard.

    The admin's address is a setting, so the shop cannot link to it itself.
    """
    return redirect_to_login(DASHBOARD, reverse("admin:login"))
