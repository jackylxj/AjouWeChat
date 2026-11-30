from django.db import models


class Account(models.Model):
    username = models.CharField(max_length=64, unique=True)
    nickname = models.CharField(max_length=64)
    avatar = models.CharField(max_length=255, blank=True, default="")
    password_hash = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "nickname": self.nickname,
            "avatar": self.avatar or "",
        }

    def __str__(self):
        return f"{self.nickname} (@{self.username})"
