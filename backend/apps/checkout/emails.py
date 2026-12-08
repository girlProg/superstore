"""The email a Confirm first customer gets once staff have checked their order."""

from django.core.mail import send_mail

from apps.checkout.models import Order, PaymentMethod


def send_confirmed_total_email(order: Order) -> None:
    missing = list(order.items.filter(available=False))
    lines = [
        f"Your order {order.reference} has been checked by {_store_name()}.",
        "",
        f"Confirmed total: \N{NAIRA SIGN}{order.confirmed_total:,.2f}",
    ]
    if missing:
        lines += ["", "Not available:", *(f"- {item.name}" for item in missing)]
    lines += ["", _pay_instruction(order), "", f"Order details: /orders/{order.id}/"]
    send_mail(
        subject=f"Order {order.reference}: your confirmed total",
        message="\n".join(lines),
        from_email=None,
        recipient_list=[order.customer_email],
    )


def _pay_instruction(order: Order) -> str:
    if order.payment_method == PaymentMethod.PAYSTACK:
        return f"Pay now: {order.paystack_authorization_url}"
    return "Pay by bank transfer using the details on the order page below."


def _store_name() -> str:
    from apps.store.models import StoreSettings  # noqa: PLC0415 (avoids an app-loading cycle)

    store = StoreSettings.objects.first()
    return store.name if store and store.name else "the store"
