from django.urls import path

from apps.basket import views

urlpatterns = [
    path("basket/", views.BasketView.as_view(), name="basket"),
]
