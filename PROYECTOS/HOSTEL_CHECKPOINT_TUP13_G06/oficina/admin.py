from django.contrib import admin

from .models import (
    Actividad, CambioSueldo, CategoriaGasto, CierreCaja, Empleado, FechaEspecial, Gasto, PaginaWeb, Promocion,
    RegistroCambio,
)


class SoloConsulta(admin.ModelAdmin):
    """Se mira pero no se agrega, cambia ni borra desde el admin."""

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Empleado)
class EmpleadoAdmin(admin.ModelAdmin):
    """Empleados, sin borrado: la baja es lógica."""

    list_display = ("nombre", "puesto", "dni", "fecha_ingreso", "activo")
    list_filter = ("puesto", "activo")
    search_fields = ("nombre", "dni")

    def get_readonly_fields(self, request, obj=None):
        """El sueldo de ingreso no se cambia después del alta (los aumentos van en CambioSueldo)."""
        return ("sueldo_mensual",) if obj else ()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CategoriaGasto)
class CategoriaGastoAdmin(admin.ModelAdmin):
    """Las categorías se pueden crear y corregir."""

    list_display = ("nombre",)
    search_fields = ("nombre",)


@admin.register(CambioSueldo)
class CambioSueldoAdmin(SoloConsulta):
    list_display = ("empleado", "desde", "sueldo", "creado")
    list_filter = ("empleado",)
    search_fields = ("empleado__nombre",)


@admin.register(Gasto)
class GastoAdmin(SoloConsulta):
    list_display = ("fecha", "categoria", "detalle", "monto", "anulado")
    list_filter = ("anulado", "categoria")
    search_fields = ("detalle", "categoria__nombre")


@admin.register(RegistroCambio)
class RegistroCambioAdmin(SoloConsulta):
    list_display = ("fecha", "quien", "accion", "objeto")
    list_filter = ("accion",)
    search_fields = ("quien", "objeto")


@admin.register(Actividad)
class ActividadAdmin(admin.ModelAdmin):
    """Las actividades se pueden crear y corregir; para quitarlas, se destilda "activa"."""

    list_display = ("nombre", "dia", "hora", "lugar", "precio", "semanal", "activa")
    list_filter = ("semanal", "activa")
    search_fields = ("nombre", "lugar")


@admin.register(Promocion)
class PromocionAdmin(SoloConsulta):
    """Solo para mirar: crear una desde acá se saltearía servicios.py y no cambiaría el precio."""

    list_display = ("nombre", "descuento", "desde", "hasta", "estado")
    search_fields = ("nombre",)


@admin.register(CierreCaja)
class CierreCajaAdmin(SoloConsulta):
    """Los cierres se hacen desde la pantalla Caja y no se corrigen."""

    list_display = ("creado", "quien", "esperado", "contado", "nota")
    search_fields = ("quien", "nota")


@admin.register(FechaEspecial)
class FechaEspecialAdmin(admin.ModelAdmin):
    list_display = ("titulo", "ingreso", "egreso", "activa")
    list_filter = ("activa",)
    search_fields = ("titulo",)


@admin.register(PaginaWeb)
class PaginaWebAdmin(SoloConsulta):
    """La portada se cambia desde Mi página."""

    list_display = ("tema", "hasta", "titulo")
