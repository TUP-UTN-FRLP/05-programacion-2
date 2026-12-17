from django.contrib import admin

from .models import DetalleVenta, Venta


class DetalleVentaInline(admin.TabularInline):
    model = DetalleVenta
    extra = 0
    readonly_fields = ('precio_unitario', 'subtotal')


@admin.register(Venta)
class VentaAdmin(admin.ModelAdmin):
    list_display = ('id', 'fecha', 'usuario', 'medio_pago', 'total')
    list_filter = ('medio_pago', 'fecha')
    date_hierarchy = 'fecha'
    inlines = (DetalleVentaInline,)
