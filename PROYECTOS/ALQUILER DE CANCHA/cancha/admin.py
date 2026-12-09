from django.contrib import admin

from .models import Cancha


@admin.register(Cancha)
class CanchaAdmin(admin.ModelAdmin):
    list_display = ("numero_cancha", "deporte", "cantidad_jugadores", "precio", "sede")
    list_filter = ("deporte", "sede")
    search_fields = ("deporte", "descripcion")
    list_select_related = ("sede",)
