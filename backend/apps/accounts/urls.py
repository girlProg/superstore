from django.urls import path

from apps.accounts import views

urlpatterns = [
    path("session/", views.SessionView.as_view(), name="session"),
    path("sign-in/", views.sign_in, name="sign-in"),
    path("auth/code/", views.RequestCodeView.as_view(), name="auth-code"),
    path("auth/sign-in/", views.SignInView.as_view(), name="auth-sign-in"),
    path("auth/sign-out/", views.SignOutView.as_view(), name="auth-sign-out"),
    path("addresses/", views.AddressListCreateView.as_view(), name="addresses"),
    path("basket/account/", views.AccountBasketView.as_view(), name="account-basket"),
]
