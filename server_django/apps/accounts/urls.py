from django.urls import path
from apps.accounts import views

urlpatterns = [
    path("register", views.register_view),
    path("login", views.login_view),
    path("me", views.me_view),
    path("avatar", views.update_avatar_view),
]
