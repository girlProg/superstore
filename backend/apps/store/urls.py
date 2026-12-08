from django.urls import path

from apps.store.views import BannerDetail, BannerList, StoreView

urlpatterns = [
    path("store/", StoreView.as_view(), name="store"),
    path("banners/", BannerList.as_view(), name="banners"),
    path("banners/<uuid:pk>/", BannerDetail.as_view(), name="banner"),
]
