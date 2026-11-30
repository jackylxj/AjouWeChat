from django.urls import path
from apps.chat import views

urlpatterns = [
    path("messages", views.get_messages_view),
    path("messages/read", views.mark_read_view),
    path("messages/<int:msg_id>/recall", views.recall_message_view),
    path("conversations", views.list_conversations_view),
    path("upload", views.upload_file_view),
]
