from django.urls import path

from apps.store.views import StoreView

urlpatterns = [path("store/", StoreView.as_view(), name="store")]
