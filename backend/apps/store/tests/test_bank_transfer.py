"""FR-05: the bank transfer account the store admin sets in the dashboard."""

import pytest
from rest_framework.test import APIClient

from apps.accounts.tests.factories import SuperuserFactory

pytestmark = pytest.mark.django_db

STORE = "/api/v1/store/"


@pytest.fixture
def staff() -> APIClient:
    client = APIClient()
    client.force_login(SuperuserFactory.create())
    return client


def test_staff_set_the_bank_transfer_account(staff: APIClient) -> None:
    response = staff.patch(
        STORE,
        {
            "bank_transfer": {
                "bank": "Generated Bank",
                "account_name": "Costcutter Supermarket",
                "account_number": "0123456789",
            }
        },
        format="json",
    )

    assert response.status_code == 200, response.content
    account = staff.get(STORE).json()["bank_transfer"]
    assert account == {
        "bank": "Generated Bank",
        "account_name": "Costcutter Supermarket",
        "account_number": "0123456789",
    }


def test_reading_the_bank_account_needs_no_sign_in() -> None:
    response = APIClient().get(STORE)

    assert response.status_code == 200
    assert response.json()["bank_transfer"] == {
        "bank": "",
        "account_name": "",
        "account_number": "",
    }
