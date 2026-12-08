from decimal import Decimal

import factory
from factory.django import DjangoModelFactory

from apps.catalog.models import Category, Group, Product


class CategoryFactory(DjangoModelFactory[Category]):
    class Meta:
        model = Category

    name = factory.Sequence(lambda n: f"Generated category {n}")


class GroupFactory(DjangoModelFactory[Group]):
    class Meta:
        model = Group

    name = factory.Sequence(lambda n: f"Generated group {n}")
    category: factory.SubFactory[Group, Category] = factory.SubFactory(CategoryFactory)


class ProductFactory(DjangoModelFactory[Product]):
    class Meta:
        model = Product

    name = factory.Sequence(lambda n: f"Generated product {n}")
    size = "500 g"
    price = Decimal("700.00")
    category: factory.SubFactory[Product, Category] = factory.SubFactory(CategoryFactory)
