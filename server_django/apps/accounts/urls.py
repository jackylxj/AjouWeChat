from django.urls import path
from apps.accounts import qr_views, views

urlpatterns = [
    path("register", views.register_view),
    path("login", views.login_view),
    path("me", views.me_view),
    path("avatar", views.update_avatar_view),
    path("qr/create", qr_views.qr_create_view),
    path("qr/status/<str:qr_id>", qr_views.qr_status_view),
    path("qr/mobile/<str:qr_id>", qr_views.qr_mobile_page_view),
    path("qr/confirm/<str:qr_id>", qr_views.qr_confirm_view),
    path("qr/cancel/<str:qr_id>", qr_views.qr_cancel_view),
]
