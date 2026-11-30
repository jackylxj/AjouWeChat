from django.db import models
from apps.accounts.models import Account


class FriendRequest(models.Model):
    from_user = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="sent_requests")
    to_user = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="received_requests")
    message = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(max_length=20, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)


class Friendship(models.Model):
    user = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="friendships")
    friend = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="friend_of")
    remark = models.CharField(max_length=64, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("user", "friend")
