from django.contrib import admin
from canchas.models import Cancha, CanchaBasquet, CanchaFutbol


@admin.register(Cancha)
class AdminCancha(admin.ModelAdmin):
    list_display = ["nombre", "tipo_deporte", "capacidad_jugadores", "precio_hora", "estado"]
    list_filter = ["estado"]
    search_fields = ["nombre"]
    ordering = ["nombre"]

    def has_add_permission(self, request):
        return False


@admin.register(CanchaBasquet)
class AdminCanchaBasquet(admin.ModelAdmin):
    list_display = ["nombre", "precio_hora", "estado"]
    list_filter = ["estado"]
    search_fields = ["nombre"]
    ordering = ["nombre"]


@admin.register(CanchaFutbol)
class AdminCanchaFutbol(admin.ModelAdmin):
    list_display = ["nombre", "cantidad_jugadores", "precio_hora", "estado"]
    list_filter = ["estado", "cantidad_jugadores"]
    search_fields = ["nombre"]
    ordering = ["nombre"]
