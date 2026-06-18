from django.contrib import admin

from .models import DemoModel, SignalLog

admin.site.register(DemoModel)
admin.site.register(SignalLog)
