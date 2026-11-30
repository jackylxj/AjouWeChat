from django.contrib import admin
from apps.chat.models import Message, ReadCursor


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("id", "sender", "target_type", "target_id", "msg_type", "created_at")


admin.site.register(ReadCursor)
