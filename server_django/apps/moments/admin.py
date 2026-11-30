from django.contrib import admin
from apps.moments.models import Moment, MomentInteraction

admin.site.register(Moment)
admin.site.register(MomentInteraction)
