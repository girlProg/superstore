"""Attempts to get bad values onto the shelf through the admin, or past its door.

Intent: step 5 of the FR-01 shelf plan asks for bad prices, a photo that is not an image,
duplicate names, deleting a category in use, a bad stock level and a user who is not a
superuser editing. What counts as bad comes from the FR-01 notes in board/features.yaml.
"""

from collections.abc import Callable
from decimal import Decimal
from io import BytesIO
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse
from PIL import Image
from pytest_django import Settings

from apps.accounts.models import User
from apps.catalog.models import Category, Product

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def media_root(settings: Settings, tmp_path: Path) -> Path:
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


@pytest.fixture
def staff(client: Client) -> Client:
    client.force_login(
        User.objects.create_superuser("generated.staff@example.com", "Generated Staff")
    )
    return client


@pytest.fixture
def snacks() -> Category:
    return Category.objects.create(name="Snacks")


@pytest.fixture
def puffs(snacks: Category) -> Product:
    return Product.objects.create(
        name="Cheese puffs", size="Big", price=Decimal("700.00"), category=snacks, stock_level=12
    )


def an_image(format_: str) -> bytes:
    content = BytesIO()
    Image.new("RGB", (64, 64), "orange").save(content, format_)
    return content.getvalue()


def fields(category: Category, **changed: object) -> dict[str, object]:
    return {
        "name": "Cheese puffs",
        "size": "Big",
        "price": "700",
        "category": str(category.id),
        "stock_level": "12",
        **changed,
    }


def list_edit(
    product: Product, *, price: str = "700.00", stock_level: str = "12"
) -> dict[str, str]:
    return {
        "form-TOTAL_FORMS": "1",
        "form-INITIAL_FORMS": "1",
        "form-0-id": str(product.id),
        "form-0-price": price,
        "form-0-stock_level": stock_level,
        "_save": "Save",
    }


def everything_on_the_shelf() -> tuple[list[object], list[object]]:
    return list(Category.objects.values()), list(Product.objects.values())


BAD_PRICES = [
    "",
    "0",
    "0.00",
    "-0.01",
    "-700",
    "700.005",  # a fraction of a kobo
    "0.001",
    "10000000000",  # thirteen digits with the two places
    "700,50",
    "N700",
    "seven hundred",
    "NaN",
    "Infinity",
]
BAD_STOCK_LEVELS = ["", "-1", "1.5", "twelve", "NaN", "2147483648", "9" * 30]


@pytest.mark.parametrize(
    ("field", "value"),
    [("price", price) for price in BAD_PRICES]
    + [("stock_level", count) for count in BAD_STOCK_LEVELS],
)
def test_a_bad_price_or_stock_level_is_refused_on_the_add_page(
    staff: Client, snacks: Category, field: str, value: str
) -> None:
    response = staff.post(reverse("admin:catalog_product_add"), fields(snacks, **{field: value}))

    assert response.status_code == 200
    assert list(response.context["adminform"].form.errors) == [field]
    assert not Product.objects.exists()


@pytest.mark.parametrize(
    ("field", "value"),
    [("price", price) for price in BAD_PRICES]
    + [("stock_level", count) for count in BAD_STOCK_LEVELS],
)
def test_a_bad_price_or_stock_level_is_refused_in_the_list(
    staff: Client, puffs: Product, field: str, value: str
) -> None:
    response = staff.post(
        reverse("admin:catalog_product_changelist"), list_edit(puffs, **{field: value})
    )

    assert response.status_code == 200
    assert list(response.context["cl"].formset.errors[0]) == [field]
    puffs.refresh_from_db()
    assert (puffs.price, puffs.stock_level) == (Decimal("700.00"), 12)


def test_the_largest_price_the_notes_allow_is_kept_exactly(staff: Client, snacks: Category) -> None:
    response = staff.post(
        reverse("admin:catalog_product_add"), fields(snacks, price="9999999999.99")
    )

    assert response.status_code == 302
    assert Product.objects.get().price == Decimal("9999999999.99")


NOT_IMAGES = {
    "text named as a picture": ("photo.png", b"not an image"),
    "an empty file": ("photo.png", b""),
    "a web page named as a picture": ("photo.jpg", b"<html><script>alert(1)</script></html>"),
    "a drawing that runs a script": (
        "photo.svg",
        b'<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>',
    ),
    "a picture named as a web page": ("photo.html", an_image("PNG")),
    "a picture cut off part way": ("photo.png", an_image("PNG")[:40]),
}


@pytest.mark.parametrize(("filename", "content"), NOT_IMAGES.values(), ids=NOT_IMAGES.keys())
def test_a_photo_that_is_not_an_image_is_refused_and_not_saved(
    staff: Client, snacks: Category, media_root: Path, filename: str, content: bytes
) -> None:
    response = staff.post(
        reverse("admin:catalog_product_add"),
        fields(snacks, photo=SimpleUploadedFile(filename, content, content_type="image/png")),
    )

    assert response.status_code == 200
    assert list(response.context["adminform"].form.errors) == ["photo"]
    assert not Product.objects.exists()
    assert not list(media_root.rglob("*"))


def test_a_bad_file_does_not_replace_the_photo_a_product_has(
    staff: Client, puffs: Product, media_root: Path
) -> None:
    puffs.photo.save("cheese-puffs.png", SimpleUploadedFile("cheese-puffs.png", an_image("PNG")))

    response = staff.post(
        reverse("admin:catalog_product_change", args=[puffs.id]),
        fields(puffs.category, photo=SimpleUploadedFile("other.png", b"not an image")),
    )

    assert response.status_code == 200
    assert "photo" in response.context["adminform"].form.errors
    puffs.refresh_from_db()
    assert puffs.photo.name == "products/cheese-puffs.png"
    assert [path.name for path in media_root.rglob("*.png")] == ["cheese-puffs.png"]


@pytest.mark.parametrize(
    ("name", "size"),
    [
        ("Cheese puffs", "Big"),
        ("CHEESE PUFFS", "bIG"),
        ("  cheese puffs  ", " Big "),
        ("Cheese puffs\u00a0", "\tBig\n"),
    ],
)
def test_adding_the_same_name_and_size_again_is_refused(
    staff: Client, puffs: Product, name: str, size: str
) -> None:
    response = staff.post(
        reverse("admin:catalog_product_add"), fields(puffs.category, name=name, size=size)
    )

    assert response.status_code == 200
    assert "A product with this name and size already exists." in response.text
    assert Product.objects.get() == puffs


def test_a_second_product_with_the_same_name_and_no_size_is_refused(
    staff: Client, snacks: Category
) -> None:
    add_url = reverse("admin:catalog_product_add")
    first = staff.post(add_url, fields(snacks, name="Table salt", size=""))

    second = staff.post(add_url, fields(snacks, name="table SALT", size="   "))

    assert (first.status_code, second.status_code) == (302, 200)
    assert "A product with this name and size already exists." in second.text
    assert Product.objects.count() == 1


def test_a_product_cannot_be_renamed_into_a_duplicate(staff: Client, puffs: Product) -> None:
    other = Product.objects.create(
        name="Plantain chips", size="Big", price=Decimal("500.00"), category=puffs.category
    )

    response = staff.post(
        reverse("admin:catalog_product_change", args=[other.id]),
        fields(puffs.category, name="cheese PUFFS", size="BIG"),
    )

    assert response.status_code == 200
    assert "A product with this name and size already exists." in response.text
    other.refresh_from_db()
    assert other.name == "Plantain chips"


def test_a_product_may_change_the_capitals_of_its_own_name(staff: Client, puffs: Product) -> None:
    response = staff.post(
        reverse("admin:catalog_product_change", args=[puffs.id]),
        fields(puffs.category, name="Cheese Puffs", size="BIG"),
    )

    assert response.status_code == 302
    puffs.refresh_from_db()
    assert (puffs.name, puffs.size) == ("Cheese Puffs", "BIG")


@pytest.mark.parametrize("route", ["its delete page", "the list's delete action"])
def test_a_category_in_use_cannot_be_deleted(staff: Client, puffs: Product, route: str) -> None:
    before = everything_on_the_shelf()
    if route == "its delete page":
        url = reverse("admin:catalog_category_delete", args=[puffs.category.id])
        data: dict[str, str] = {"post": "yes"}
    else:
        url = reverse("admin:catalog_category_changelist")
        data = {
            "action": "delete_selected",
            "_selected_action": str(puffs.category.id),
            "post": "yes",
        }

    response = staff.post(url, data)

    # The page that explains the refusal, not a redirect after deleting and not a crash.
    assert response.status_code == 200
    assert response.context["protected"]
    assert everything_on_the_shelf() == before


def test_a_category_no_product_uses_can_be_deleted(staff: Client, snacks: Category) -> None:
    response = staff.post(
        reverse("admin:catalog_category_delete", args=[snacks.id]), {"post": "yes"}
    )

    assert response.status_code == 302
    assert not Category.objects.exists()


def sign_in_nobody(client: Client) -> None:
    client.logout()


def sign_in_a_user(client: Client) -> None:
    client.force_login(User.objects.create_user("generated.user@example.com", "Generated User"))


def sign_in_an_inactive_superuser(client: Client) -> None:
    user = User.objects.create_superuser("generated.gone@example.com", "Generated Gone")
    client.force_login(user)
    User.objects.filter(pk=user.pk).update(is_active=False)


def sign_in_a_superuser_then_remove_the_right(client: Client) -> None:
    user = User.objects.create_superuser("generated.former@example.com", "Generated Former")
    client.force_login(user)
    User.objects.filter(pk=user.pk).update(is_superuser=False)


def edits(puffs: Product) -> list[tuple[str, dict[str, object]]]:
    spare = Category.objects.create(name="Drinks")
    return [
        (reverse("admin:catalog_product_add"), fields(spare, name="Added")),
        (reverse("admin:catalog_product_change", args=[puffs.id]), fields(spare, price="1")),
        (reverse("admin:catalog_product_changelist"), {**list_edit(puffs, price="1")}),
        (
            reverse("admin:catalog_product_changelist"),
            {"action": "delete_selected", "_selected_action": str(puffs.id), "post": "yes"},
        ),
        (reverse("admin:catalog_product_delete", args=[puffs.id]), {"post": "yes"}),
        (reverse("admin:catalog_category_add"), {"name": "Added"}),
        (reverse("admin:catalog_category_change", args=[spare.id]), {"name": "Renamed"}),
        (reverse("admin:catalog_category_delete", args=[spare.id]), {"post": "yes"}),
    ]


@pytest.mark.parametrize(
    "sign_in",
    [
        sign_in_nobody,
        sign_in_a_user,
        sign_in_an_inactive_superuser,
        sign_in_a_superuser_then_remove_the_right,
    ],
)
def test_only_an_active_superuser_can_edit_the_shelf(
    client: Client, puffs: Product, sign_in: Callable[[Client], None]
) -> None:
    attempts = edits(puffs)
    before = everything_on_the_shelf()
    sign_in(client)

    for url, data in attempts:
        for response in (client.get(url), client.post(url, data)):
            assert response.status_code == 302, url
            assert response["Location"].startswith(reverse("admin:login")), url

    assert everything_on_the_shelf() == before
