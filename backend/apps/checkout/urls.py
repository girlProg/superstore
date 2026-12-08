from django.urls import path

from apps.checkout import views

urlpatterns = [
    path("delivery-slots/", views.DeliverySlotsView.as_view(), name="delivery-slots"),
    path("checkout/", views.CheckoutView.as_view(), name="checkout"),
    path("orders/", views.OrderListView.as_view(), name="order-list"),
    path("orders/<uuid:id>/", views.OrderDetailView.as_view(), name="order-detail"),
    path(
        "staff/orders/<uuid:order_id>/",
        views.StaffOrderItemsView.as_view(),
        name="staff-order-items",
    ),
    path(
        "staff/orders/<uuid:order_id>/confirm/",
        views.ConfirmOrderView.as_view(),
        name="staff-order-confirm",
    ),
    path(
        "staff/orders/<uuid:order_id>/mark-transfer-received/",
        views.MarkTransferReceivedView.as_view(),
        name="staff-order-transfer-received",
    ),
    path(
        "payments/paystack/webhook/",
        views.PaystackWebhookView.as_view(),
        name="paystack-webhook",
    ),
]
