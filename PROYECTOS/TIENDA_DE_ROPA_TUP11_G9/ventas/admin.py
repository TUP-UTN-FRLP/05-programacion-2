from django.contrib import admin

from .models import Venta
from .servicios import eliminar_venta, modificar_venta, registrar_venta


@admin.register(Venta)
class VentaAdmin(admin.ModelAdmin):
    list_display = ("id", "cliente", "producto", "cantidad", "monto", "fecha")
    list_filter = ("fecha",)

    @admin.display(description="Monto")
    def monto(self, obj):
        return obj.subtotal()

    # Alta y modificación pasan por los servicios para mantener el stock al día.
    def save_model(self, request, obj, form, change):
        if change:
            modificar_venta(obj, obj.cliente, obj.producto, obj.cantidad, obj.fecha)
        else:
            venta = registrar_venta(obj.cliente, obj.producto, obj.cantidad, obj.fecha)
            obj.pk = venta.pk
            obj._state.adding = False

    # La baja (una o varias) devuelve las unidades al stock.
    def delete_model(self, request, obj):
        eliminar_venta(obj)

    def delete_queryset(self, request, queryset):
        for venta in queryset:
            eliminar_venta(venta)
