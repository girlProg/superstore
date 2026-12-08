"""The email a customer gets when they ask to sign in with their email address."""

from django.core.mail import send_mail

CODE_TTL_MINUTES = 10


def send_code_email(to_email: str, code: str) -> None:
    send_mail(
        subject="Your sign-in code",
        message=(
            f"Your sign-in code is {code}.\n\n"
            f"It expires in {CODE_TTL_MINUTES} minutes. If you did not ask for this, "
            "you can ignore this email."
        ),
        from_email=None,
        recipient_list=[to_email],
    )
