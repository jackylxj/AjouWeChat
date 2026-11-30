from django.contrib import admin
from apps.accounts.models import Account


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = ("id", "username", "nickname", "created_at")
    search_fields = ("username", "nickname")
