from django.urls import path

from apps.accounts import views

urlpatterns = [
    path("session/", views.SessionView.as_view(), name="session"),
    path("sign-in/", views.sign_in, name="sign-in"),
]
