from django.urls import path

from apps.checkout import views

urlpatterns = [
    path("checkout/", views.CheckoutView.as_view(), name="checkout"),
    path("orders/", views.OrderListView.as_view(), name="order-list"),
    path("orders/<uuid:id>/", views.OrderDetailView.as_view(), name="order-detail"),
    path(
        "orders/<uuid:order_id>/items/<uuid:item_id>/",
        views.MarkOrderItemView.as_view(),
        name="order-item-mark",
    ),
    path(
        "orders/<uuid:order_id>/confirm/",
        views.ConfirmOrderView.as_view(),
        name="order-confirm",
    ),
    path(
        "orders/<uuid:order_id>/transfer-received/",
        views.MarkTransferReceivedView.as_view(),
        name="order-transfer-received",
    ),
    path(
        "payments/paystack/callback/",
        views.PaystackCallbackView.as_view(),
        name="paystack-callback",
    ),
    path(
        "payments/paystack/webhook/",
        views.PaystackWebhookView.as_view(),
        name="paystack-webhook",
    ),
]
