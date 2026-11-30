from django.contrib import admin
from apps.groups.models import ChatGroup, GroupMember

admin.site.register(ChatGroup)
admin.site.register(GroupMember)
