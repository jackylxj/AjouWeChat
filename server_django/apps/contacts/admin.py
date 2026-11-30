from django.contrib import admin
from apps.contacts.models import FriendRequest, Friendship

admin.site.register(FriendRequest)
admin.site.register(Friendship)
