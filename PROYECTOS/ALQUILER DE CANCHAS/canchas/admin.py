from django.contrib import admin
from .models import Deporte


@admin.register(Deporte)
class DeporteAdmin(admin.ModelAdmin):
    list_display = ['nombre']
    search_fields = ['nombre']