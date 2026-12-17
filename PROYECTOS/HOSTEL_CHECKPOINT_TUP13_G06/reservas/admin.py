from django.contrib import admin

from .models import Reserva


@admin.register(Reserva)
class ReservaAdmin(admin.ModelAdmin):
    """Admin de reservas: solo consulta y cancelación (no crea ni borra)."""

    list_display = [
        "id", "huesped", "habitacion", "ingreso", "egreso",
        "personas", "total", "estado", "creada",
    ]
    list_filter = ["estado", "habitacion", "ingreso"]
    search_fields = ["huesped__nombre", "huesped__documento"]
    date_hierarchy = "ingreso"
    readonly_fields = [
        "huesped", "habitacion", "ingreso", "egreso",
        "personas", "total", "estado", "creada",
    ]
    actions = ["cancelar_reservas"]

    def has_add_permission(self, request):
        """Crear desde el admin se saltearía servicios.py."""
        return False

    def has_delete_permission(self, request, obj=None):
        """La baja de una reserva es cancelarla, no borrarla."""
        return False

    @admin.action(description="Cancelar reservas seleccionadas")
    def cancelar_reservas(self, request, queryset):
        """Cancela las reservas que se pueden y avisa cuántas no."""
        canceladas = 0
        omitidas = 0
        for reserva in queryset:
            if reserva.puede_cancelarse:
                reserva.cancelar()
                canceladas += 1
            else:
                omitidas += 1
        self.message_user(request, f"Se cancelaron {canceladas} reservas.")
        if omitidas:
            self.message_user(
                request,
                f"No se pudieron cancelar {omitidas} reservas (ya canceladas o finalizadas).",
                level="warning",
            )
