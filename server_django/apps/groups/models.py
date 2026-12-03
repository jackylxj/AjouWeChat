from django.conf import settings
from django.db import models
from apps.accounts.models import Account


class ChatGroup(models.Model):
    name = models.CharField(max_length=120)
    announcement = models.TextField(blank=True, default="")
    owner = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="owned_groups")
    max_members = models.IntegerField(default=settings.MAX_GROUP_MEMBERS)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class GroupMember(models.Model):
    group = models.ForeignKey(ChatGroup, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="group_memberships")
    role = models.CharField(max_length=20, default="member")
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("group", "user")
