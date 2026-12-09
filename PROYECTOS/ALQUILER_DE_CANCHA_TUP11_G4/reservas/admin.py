from django.contrib import admin
from reservas.models import Reserva


@admin.register(Reserva)
class AdminReserva(admin.ModelAdmin):
    list_display = [
        "cancha",
        "cliente",
        "fecha",
        "hora_inicio",
        "horas",
        "estado",
        "monto_total",
    ]
    list_filter = ["estado", "fecha", "cancha"]
    search_fields = ["cliente__nombre", "cliente__dni", "cancha__nombre"]
    ordering = ["-fecha", "-hora_inicio"]
