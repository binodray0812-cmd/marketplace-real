from django.urls import path
from django.contrib.sitemaps.views import sitemap
from . import views

app_name = "catalog"
urlpatterns = [
    path("service-worker.js", views.pwa_service_worker, name="pwa_service_worker"),
    path("robots.txt", views.robots_txt, name="robots"),
    path("sitemap.xml", sitemap, {"sitemaps": {"store": views.StoreSitemap}}, name="sitemap"),
    path("", views.product_list, name="product_list"),
    path("saved/", views.wishlist_view, name="wishlist"),
    path("saved/toggle/<int:pk>/", views.wishlist_toggle, name="wishlist_toggle"),
    path("product/<int:pk>/", views.product_detail, name="product_detail"),
    path("cart/", views.cart_view, name="cart"),
    path("cart/add/<int:pk>/", views.cart_add, name="cart_add"),
    path("cart/update/<int:pk>/", views.cart_update, name="cart_update"),
    path("checkout/", views.checkout, name="checkout"),
    path("payments/stripe/webhook/", views.stripe_webhook, name="stripe_webhook"),
    path("order/<uuid:reference>/", views.order_confirmation, name="order_confirmation"),
]
