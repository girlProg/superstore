from django.urls import path

from apps.catalog import views

urlpatterns = [
    path("categories/", views.CategoryList.as_view(), name="categories"),
    path(
        "categories/<uuid:category_pk>/groups/",
        views.GroupList.as_view(),
        name="groups",
    ),
    path(
        "categories/<uuid:category_pk>/groups/<uuid:pk>/",
        views.GroupDetail.as_view(),
        name="group",
    ),
    path("products/", views.ProductList.as_view(), name="products"),
    path("products/<uuid:pk>/", views.ProductDetail.as_view(), name="product"),
    path(
        "products/<uuid:pk>/similar/",
        views.SimilarProductList.as_view(),
        name="similar-products",
    ),
]
