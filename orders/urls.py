from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
    path("checkout/", views.checkout, name="checkout"),
    path("success/<int:pk>/", views.success, name="success"),
    path("", views.order_history, name="history"),
    path("<int:pk>/", views.order_detail, name="detail"),
]
