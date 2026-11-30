from django.urls import path
from apps.groups import views

urlpatterns = [
    path("groups", views.groups_root_view),
    path("groups/<int:group_id>/members", views.group_members_view),
    path("groups/<int:group_id>/invite", views.invite_members_view),
]
