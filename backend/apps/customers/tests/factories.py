import factory
from factory.django import DjangoModelFactory

from apps.customers.models import Address, Customer


class CustomerFactory(DjangoModelFactory[Customer]):
    class Meta:
        model = Customer

    email = factory.Sequence(lambda n: f"generated-customer-{n}@example.com")


class AddressFactory(DjangoModelFactory[Address]):
    class Meta:
        model = Address

    customer: factory.SubFactory[Address, Customer] = factory.SubFactory(CustomerFactory)
    street_address = factory.Sequence(lambda n: f"{n} Generated Street")
    area = "Generated Area"
