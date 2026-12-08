"""The rules in the FR-01, FR-12, FR-13 and FR-18 notes in board/features.yaml, and ADR 0001."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import ProtectedError

from apps.catalog.models import Category, Group, Product
from apps.catalog.tests.factories import CategoryFactory, GroupFactory, ProductFactory

pytestmark = pytest.mark.django_db


def test_category_and_product_ids_are_time_ordered_uuids() -> None:
    product = ProductFactory.create()

    assert product.id.version == 7
    assert product.category.id.version == 7


def test_two_products_cannot_share_a_name_and_size_in_any_capitals() -> None:
    ProductFactory.create(name="Cheese puffs", size="Big")
    again = ProductFactory.build(name="CHEESE PUFFS", size="big", category=CategoryFactory.create())

    with pytest.raises(ValidationError, match="A product with this name and size already exists"):
        again.full_clean()
    with pytest.raises(IntegrityError):
        again.save()


def test_each_size_of_a_name_is_its_own_product() -> None:
    ProductFactory.create(name="Cheese puffs", size="Big")
    small = ProductFactory.build(
        name="Cheese puffs", size="Small", category=CategoryFactory.create()
    )

    small.full_clean()
    small.save()

    assert Product.objects.filter(name="Cheese puffs").count() == 2


def test_two_categories_cannot_share_a_name_in_any_capitals() -> None:
    CategoryFactory.create(name="Snacks")

    with pytest.raises(ValidationError, match="A category with this name already exists"):
        Category(name="snacks").full_clean()


# FR-13: round category pictures in staff order.


def test_categories_show_in_the_order_staff_set_then_by_name() -> None:
    CategoryFactory.create(name="Zucchini", position=1)
    CategoryFactory.create(name="Apples", position=2)
    CategoryFactory.create(name="Bread", position=1)

    assert list(Category.objects.values_list("name", flat=True)) == [
        "Bread",
        "Zucchini",
        "Apples",
    ]


def test_a_category_starts_with_no_photo_and_order_zero() -> None:
    category = CategoryFactory.create()

    assert category.photo.name == ""
    assert category.position == 0


@pytest.mark.parametrize("price", [Decimal("0.00"), Decimal("-1.00")])
def test_a_price_must_be_more_than_zero(price: Decimal) -> None:
    product = ProductFactory.build(price=price, category=CategoryFactory.create())

    with pytest.raises(ValidationError) as refused:
        product.full_clean()
    assert "price" in refused.value.message_dict
    with pytest.raises(IntegrityError):
        product.save()


def test_a_price_of_one_kobo_is_kept_exactly() -> None:
    product = ProductFactory.build(price=Decimal("0.01"), category=CategoryFactory.create())

    product.full_clean()
    product.save()
    product.refresh_from_db()

    assert product.price == Decimal("0.01")


def test_size_and_photo_may_be_empty_and_the_stock_level_starts_at_zero() -> None:
    product = Product(name="Table salt", price=Decimal("150.00"), category=CategoryFactory.create())

    product.full_clean()
    product.save()
    product.refresh_from_db()

    assert product.size == ""
    assert not product.photo
    assert product.stock_level == 0


def test_a_stock_level_cannot_be_below_zero() -> None:
    product = ProductFactory.build(stock_level=-1, category=CategoryFactory.create())

    with pytest.raises(ValidationError) as refused:
        product.full_clean()

    assert "stock_level" in refused.value.message_dict


def test_a_category_that_a_product_uses_cannot_be_deleted() -> None:
    product = ProductFactory.create()

    with pytest.raises(ProtectedError):
        product.category.delete()


# FR-18: groups inside a category.


def test_a_product_may_belong_to_a_group_inside_its_category() -> None:
    dairy = CategoryFactory.create(name="Dairy and eggs")
    eggs = GroupFactory.create(name="Eggs", category=dairy)
    product = ProductFactory.build(category=dairy, group=eggs)

    product.full_clean()
    product.save()
    product.refresh_from_db()

    assert product.group == eggs


def test_a_product_with_no_group_still_belongs_to_its_category() -> None:
    product = ProductFactory.create()

    assert product.group is None
    assert product.category is not None


def test_a_products_group_must_be_inside_its_own_category() -> None:
    dairy = CategoryFactory.create(name="Dairy and eggs")
    snacks_group = GroupFactory.create(name="Crisps", category=CategoryFactory.create())
    product = ProductFactory.build(category=dairy, group=snacks_group)

    with pytest.raises(ValidationError, match="The group must be inside this product's own cate"):
        product.full_clean()


def test_two_groups_cannot_share_a_name_in_the_same_category_in_any_capitals() -> None:
    dairy = CategoryFactory.create(name="Dairy and eggs")
    GroupFactory.create(name="Eggs", category=dairy)

    with pytest.raises(ValidationError, match="A group with this name already exists"):
        Group(name="eggs", category=dairy).full_clean()


def test_two_categories_may_each_have_a_group_with_the_same_name() -> None:
    eggs_in_dairy = GroupFactory.create(name="Eggs", category=CategoryFactory.create())
    other_category = CategoryFactory.create()
    other_eggs = Group(name="Eggs", category=other_category)

    other_eggs.full_clean()
    other_eggs.save()

    assert eggs_in_dairy.pk != other_eggs.pk


def test_a_group_that_a_product_uses_cannot_be_deleted() -> None:
    product = ProductFactory.create()
    group = GroupFactory.create(category=product.category)
    product.group = group
    product.save()

    with pytest.raises(ProtectedError):
        group.delete()


# FR-12: price cuts with the old price struck through.


def test_a_cut_price_must_be_less_than_the_old_price() -> None:
    product = ProductFactory.build(
        price=Decimal("700.00"),
        cut_price=Decimal("700.00"),
        cut_starts=date(2026, 1, 1),
        cut_ends=date(2026, 1, 31),
    )

    with pytest.raises(ValidationError, match="The cut price must be less than the old price"):
        product.full_clean()


@pytest.mark.parametrize("cut_price", [Decimal("0.00"), Decimal("-1.00")])
def test_a_cut_price_must_be_more_than_zero(cut_price: Decimal) -> None:
    product = ProductFactory.build(
        price=Decimal("700.00"),
        cut_price=cut_price,
        cut_starts=date(2026, 1, 1),
        cut_ends=date(2026, 1, 31),
    )

    with pytest.raises(ValidationError) as refused:
        product.full_clean()
    assert "cut_price" in refused.value.message_dict


def test_a_cut_needs_a_price_and_both_dates_together() -> None:
    product = ProductFactory.build(price=Decimal("700.00"), cut_price=Decimal("650.00"))

    with pytest.raises(ValidationError, match="needs a cut price, a start date and an end date"):
        product.full_clean()


def test_a_cut_end_date_cannot_be_before_its_start_date() -> None:
    product = ProductFactory.build(
        price=Decimal("700.00"),
        cut_price=Decimal("650.00"),
        cut_starts=date(2026, 1, 31),
        cut_ends=date(2026, 1, 1),
    )

    with pytest.raises(ValidationError, match="The end date cannot be before the start date"):
        product.full_clean()


def test_a_product_with_no_cut_has_no_active_cut() -> None:
    assert ProductFactory.build().active_cut() is None


def test_a_cut_outside_its_dates_is_not_active() -> None:
    today = date(2026, 6, 15)
    before = ProductFactory.build(
        cut_price=Decimal("650.00"), cut_starts=date(2026, 7, 1), cut_ends=date(2026, 7, 31)
    )
    after = ProductFactory.build(
        cut_price=Decimal("650.00"), cut_starts=date(2026, 5, 1), cut_ends=date(2026, 5, 31)
    )

    assert before.active_cut(today) is None
    assert after.active_cut(today) is None


def test_a_cut_inside_its_dates_shows_the_cut_price_and_the_percentage_off() -> None:
    today = date(2026, 6, 15)
    product = ProductFactory.build(
        price=Decimal("700.00"),
        cut_price=Decimal("525.00"),
        cut_starts=today - timedelta(days=1),
        cut_ends=today + timedelta(days=1),
    )

    assert product.active_cut(today) == (Decimal("525.00"), 25)
