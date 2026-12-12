from django.contrib import admin

from reservas.models import ConfiguracionHorario, Reserva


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


@admin.register(ConfiguracionHorario)
class ConfiguracionHorarioAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        if ConfiguracionHorario.objects.exists():
            return False
        return super().has_add_permission(request)
