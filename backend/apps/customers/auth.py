"""A customer's sign-in state, kept in the session under its own key.

Separate from staff sign-in (`apps.accounts`), which uses Django's own auth system:
a customer has no password and is never `request.user`.
"""

from typing import TYPE_CHECKING

from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.customers.models import Customer

if TYPE_CHECKING:
    from rest_framework.request import Request
    from rest_framework.views import APIView

SESSION_KEY = "customer_id"


def get_current_customer(request: Request) -> Customer | None:
    customer_id = request.session.get(SESSION_KEY)
    if not customer_id:
        return None
    return Customer.objects.filter(pk=customer_id).first()


def log_in_customer(request: Request, customer: Customer) -> None:
    # Rotates the session id, so a session fixed before sign-in gains no access.
    request.session.cycle_key()
    request.session[SESSION_KEY] = str(customer.id)


def log_out_customer(request: Request) -> None:
    request.session.pop(SESSION_KEY, None)


class IsCustomerAuthenticated(BasePermission):
    """A signed-in customer only. A write also needs the CSRF token their page holds.

    Customer sign-in sets a session key directly, never `django.contrib.auth.login`,
    so DRF's own CSRF check (tied to `request.user`) never runs for it; this enforces
    the same check basket writes already demand of a signed-in staff session.
    """

    def has_permission(self, request: Request, _view: APIView) -> bool:
        customer = get_current_customer(request)
        if customer is None:
            return False
        if request.method not in SAFE_METHODS:
            SessionAuthentication().enforce_csrf(request)
        request.customer = customer  # type: ignore[attr-defined]
        return True
