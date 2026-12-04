from decimal import Decimal

import factory
from factory.django import DjangoModelFactory

from apps.catalog.models import Category, Product


class CategoryFactory(DjangoModelFactory[Category]):
    class Meta:
        model = Category

    name = factory.Sequence(lambda n: f"Generated category {n}")


class ProductFactory(DjangoModelFactory[Product]):
    class Meta:
        model = Product

    name = factory.Sequence(lambda n: f"Generated product {n}")
    size = "500 g"
    price = Decimal("700.00")
    category: factory.SubFactory[Product, Category] = factory.SubFactory(CategoryFactory)
