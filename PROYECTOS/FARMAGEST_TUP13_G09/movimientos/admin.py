from django.contrib import admin

from .models import MovimientoStock


@admin.register(MovimientoStock)
class MovimientoStockAdmin(admin.ModelAdmin):
    list_display = ("fecha", "tipo", "medicamento", "cantidad", "proveedor")
    list_filter = ("tipo", "fecha", "proveedor")
    search_fields = ("medicamento__nombre", "proveedor__razon_social")
    date_hierarchy = "fecha"

    # Los movimientos solo se crean desde los servicios (servicios.py),
    # para que el stock y el historial siempre coincidan.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
