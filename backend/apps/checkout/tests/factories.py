from decimal import Decimal

import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from apps.catalog.models import Product
from apps.catalog.tests.factories import ProductFactory
from apps.checkout.models import FulfilmentMode, Order, OrderItem, PaymentMethod


class OrderFactory(DjangoModelFactory[Order]):
    class Meta:
        model = Order

    fulfilment_mode = FulfilmentMode.PAY_NOW
    payment_method = PaymentMethod.BANK_TRANSFER
    customer_phone = "08012345678"
    address_street = "4 Example Street"
    address_area = "Wuse"
    delivery_at = factory.LazyFunction(timezone.now)
    subtotal = Decimal("1000.00")


class OrderItemFactory(DjangoModelFactory[OrderItem]):
    class Meta:
        model = OrderItem

    order: factory.SubFactory[OrderItem, Order] = factory.SubFactory(OrderFactory)
    product: factory.SubFactory[OrderItem, Product] = factory.SubFactory(ProductFactory)
    name = factory.Sequence(lambda n: f"Generated item {n}")
    unit_price = Decimal("500.00")
    quantity = 1
    missing_item_choice = "ask"
