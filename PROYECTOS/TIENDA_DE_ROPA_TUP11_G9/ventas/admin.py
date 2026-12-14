from django.contrib import admin

from .models import Venta
from .servicios import registrar_venta


@admin.register(Venta)
class VentaAdmin(admin.ModelAdmin):
    list_display = ("id", "cliente", "producto", "cantidad", "fecha")
    list_filter = ("fecha",)

    def save_model(self, request, obj, form, change):
        # Las altas pasan por el servicio para que descuenten stock
        venta = registrar_venta(obj.cliente, obj.producto, obj.cantidad, obj.fecha)
        obj.pk = venta.pk

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
