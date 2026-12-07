from django.urls import path

from apps.catalog import views

urlpatterns = [
    path("categories/", views.CategoryList.as_view(), name="categories"),
    path("products/", views.ProductList.as_view(), name="products"),
    path("products/<uuid:pk>/", views.ProductDetail.as_view(), name="product"),
]
