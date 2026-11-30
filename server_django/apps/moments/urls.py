from django.urls import path
from apps.moments import views

urlpatterns = [
    path("moments", views.moments_root_view),
    path("moments/<int:moment_id>", views.delete_moment_view),
    path("moments/<int:moment_id>/like", views.like_moment_view),
    path("moments/<int:moment_id>/comment", views.comment_moment_view),
]
