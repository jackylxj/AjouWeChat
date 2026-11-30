from django.db import models
from apps.accounts.models import Account


class Moment(models.Model):
    user = models.ForeignKey(Account, on_delete=models.CASCADE, related_name="moments")
    content = models.TextField(blank=True, default="")
    images_json = models.TextField(default="[]")
    created_at = models.DateTimeField(auto_now_add=True)


class MomentInteraction(models.Model):
    moment = models.ForeignKey(Moment, on_delete=models.CASCADE, related_name="interactions")
    user = models.ForeignKey(Account, on_delete=models.CASCADE)
    type = models.CharField(max_length=16)  # like | comment
    comment_text = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
