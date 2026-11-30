from django.conf import settings
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path, re_path
from django.views.static import serve


def health(_request):
    return JsonResponse({"ok": True, "backend": "django-channels"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health", health),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/", include("apps.contacts.urls")),
    path("api/", include("apps.groups.urls")),
    path("api/", include("apps.chat.urls")),
    path("api/", include("apps.moments.urls")),
    re_path(r"^uploads/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
]
