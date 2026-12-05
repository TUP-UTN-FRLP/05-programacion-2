from django.contrib import admin

from .models import Clase


@admin.register(Clase)
class ClaseAdmin(admin.ModelAdmin):
    list_display = ['actividad', 'dia', 'horario', 'cupo_maximo']
    list_filter = ['dia']
    search_fields = ['actividad',]