from django.contrib import admin

from .models import Reserva

@admin.register(Reserva)
class ReservaAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "cliente",
        "cancha",
        "fecha",
        "hora_inicio",
        "hora_fin",
        "estado",
        "fecha_creacion",
    )
    list_filter = ("estado", "fecha", "cancha")
    search_fields = ("cliente__nombre", "cliente__apellido", "cancha__deporte")
    ordering = ("fecha", "hora_inicio")
    readonly_fields = ("fecha_creacion", "fecha_actualizacion")
    date_hierarchy = "fecha"
