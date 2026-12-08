from django.urls import path

from apps.catalog import views

urlpatterns = [
    path("categories/", views.CategoryList.as_view(), name="categories"),
    path("categories/<uuid:pk>/", views.CategoryDetail.as_view(), name="category"),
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
    path(
        "products/<uuid:pk>/photos/",
        views.ProductPhotoList.as_view(),
        name="product-photos",
    ),
    path(
        "products/<uuid:product_pk>/photos/<uuid:pk>/",
        views.ProductPhotoDetail.as_view(),
        name="product-photo",
    ),
    path(
        "products/<uuid:product_pk>/photos/<uuid:pk>/move/",
        views.ProductPhotoMove.as_view(),
        name="product-photo-move",
    ),
]
