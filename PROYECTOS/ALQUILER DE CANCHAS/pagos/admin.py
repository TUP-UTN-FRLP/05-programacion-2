from django.contrib import admin

from .models import Pago


@admin.register(Pago)
class PagoAdmin(admin.ModelAdmin):
    list_display = ['pk', 'reserva', 'fecha', 'importe', 'medio_pago', 'estado', 'registrado_por']
    list_filter = ['estado', 'medio_pago', 'fecha']
    search_fields = ['reserva__cliente', 'reserva__usuario__email', 'observacion']
    readonly_fields = ['registrado_en', 'anulado_en']

    def has_delete_permission(self, request, obj=None):
        # Los pagos no se borran: se anulan, para conservar el historial de caja.
        return False