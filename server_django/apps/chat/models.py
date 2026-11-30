from django.db import models
from apps.accounts.models import Account


class Message(models.Model):
    sender = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="sent_messages")
    target_type = models.CharField(max_length=16)  # private | group
    target_id = models.IntegerField()
    msg_type = models.CharField(max_length=16, default="text")  # text | image | file
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def to_dict(self):
        return {
            "id": self.id,
            "sender_id": self.sender_id,
            "sender_nickname": self.sender.nickname,
            "sender_avatar": self.sender.avatar or "",
            "target_type": self.target_type,
            "target_id": self.target_id,
            "msg_type": self.msg_type,
            "content": self.content,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M:%S"),
        }


class ReadCursor(models.Model):
    user = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="read_cursors")
    target_type = models.CharField(max_length=16)
    target_id = models.IntegerField()
    last_read_msg_id = models.IntegerField(default=0)

    class Meta:
        unique_together = ("user", "target_type", "target_id")
