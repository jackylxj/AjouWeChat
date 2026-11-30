from django.urls import path
from apps.contacts import views

urlpatterns = [
    path("users/search", views.search_users_view),
    path("users/<int:user_id>", views.user_profile_view),
    path("friends/request", views.send_friend_request_view),
    path("friends/requests", views.list_friend_requests_view),
    path("friends/requests/<int:request_id>/accept", views.accept_friend_request_view),
    path("friends/requests/<int:request_id>/reject", views.reject_friend_request_view),
    path("friends/<int:friend_id>/remark", views.update_friend_remark_view),
    path("friends", views.list_friends_view),
]
