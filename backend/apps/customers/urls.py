from django.urls import path

from apps.customers import views

urlpatterns = [
    path("customers/code/", views.RequestCodeView.as_view(), name="customers-code"),
    path("customers/sign-in/", views.VerifyCodeView.as_view(), name="customers-sign-in"),
    path("customers/sign-out/", views.SignOutView.as_view(), name="customers-sign-out"),
    path("customers/session/", views.SessionView.as_view(), name="customers-session"),
    path("customers/basket/", views.CustomerBasketView.as_view(), name="customers-basket"),
    path(
        "customers/addresses/",
        views.AddressListCreateView.as_view(),
        name="customers-addresses",
    ),
    path(
        "customers/addresses/<uuid:pk>/",
        views.AddressDetailView.as_view(),
        name="customers-address-detail",
    ),
]
