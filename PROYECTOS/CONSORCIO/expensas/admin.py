from django.contrib import admin, messages
from django.db import transaction

from . import servicios
from .forms import ExpensaAdminForm, GastoAdminForm
from .models import CuponPago, Expensa, Gasto, ItemExpensa


def sin_borrado_masivo(acciones):
    """
    Saca la acción "Eliminar seleccionados": borra en bloque sin pasar por las
    reglas de cada objeto. Gastos y expensas se borran de a uno.
    """
    acciones.pop('delete_selected', None)
    return acciones


class SoloLecturaMixin:
    """Los cupones solo se generan y pagan por los servicios: en el admin, solo se miran."""

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class CuponPagoInline(SoloLecturaMixin, admin.TabularInline):
    model = CuponPago
    fields = ['codigo', 'monto', 'estado', 'generado_por', 'creado', 'vence', 'pagado_por', 'pagado_en']
    readonly_fields = fields
    extra = 0
    show_change_link = True


class ItemExpensaInline(SoloLecturaMixin, admin.TabularInline):
    """
    El detalle de gastos se crea solo al generar las expensas: acá, solo lectura.
    (ItemExpensa no se registra aparte: si estuviera registrado sin permiso de
    borrar, el admin no dejaría borrar una expensa impaga que tiene detalle.)
    """
    model = ItemExpensa
    fields = ['categoria', 'descripcion', 'monto_gasto', 'porcentaje', 'monto']
    readonly_fields = fields
    extra = 0


@admin.register(Gasto)
class GastoAdmin(admin.ModelAdmin):
    # Las reglas (período emitido) están en GastoAdminForm.clean(): se ven como
    # mensaje en el formulario.
    form = GastoAdminForm
    list_display = ['periodo', 'categoria', 'descripcion', 'monto']
    list_filter = ['anio', 'mes', 'categoria']
    search_fields = ['descripcion']

    @admin.display(description='Período', ordering='anio')
    def periodo(self, gasto):
        return gasto.periodo

    def has_delete_permission(self, request, obj=None):
        # Borrar no tiene formulario: el gasto de un período emitido no se puede borrar.
        if obj is not None and servicios.periodo_emitido(obj.mes, obj.anio):
            return False
        return super().has_delete_permission(request, obj)

    def get_actions(self, request):
        return sin_borrado_masivo(super().get_actions(request))


@admin.register(CuponPago)
class CuponPagoAdmin(SoloLecturaMixin, admin.ModelAdmin):
    list_display = ['codigo', 'expensa', 'monto', 'estado', 'pagado_por', 'pagado_en']
    list_filter = ['estado']
    list_select_related = ['expensa__unidad', 'pagado_por']
    search_fields = ['codigo']
    readonly_fields = ['codigo', 'expensa', 'monto', 'estado', 'generado_por', 'creado', 'vence',
                       'pagado_por', 'pagado_en']


@admin.register(Expensa)
class ExpensaAdmin(admin.ModelAdmin):
    # ExpensaAdminForm.clean(): una pagada no cambia nada y una con detalle no
    # cambia unidad, período ni monto (mensaje en el formulario, no error 500).
    form = ExpensaAdminForm
    list_display = ['unidad', 'titular', 'periodo', 'monto', 'pagada', 'fecha_pago']
    list_filter = ['pagada', 'anio', 'mes']
    list_select_related = ['unidad__titular']
    search_fields = ['unidad__depto', 'unidad__titular__nombre']
    autocomplete_fields = ['unidad']
    list_per_page = 50
    actions = ['marcar_como_pagadas']
    inlines = [ItemExpensaInline, CuponPagoInline]

    def has_delete_permission(self, request, obj=None):
        # Una expensa pagada no se borra (como en la pantalla de administración).
        if obj is not None and obj.pagada:
            return False
        return super().has_delete_permission(request, obj)

    def get_actions(self, request):
        return sin_borrado_masivo(super().get_actions(request))

    def save_model(self, request, obj, form, change):
        # Editar a mano (monto, período, o marcarla pagada) deja sin efecto los
        # cupones pendientes. El admin ya envuelve el guardado en una transacción.
        super().save_model(request, obj, form, change)
        if change:
            servicios.anular_cupones_pendientes(obj)

    @admin.display(description='Titular', ordering='unidad__titular__nombre')
    def titular(self, expensa):
        return expensa.unidad.titular.nombre

    @admin.display(description='Período', ordering='anio')
    def periodo(self, expensa):
        return f'{expensa.mes:02d}/{expensa.anio}'

    @admin.action(description='Marcar como pagadas las expensas seleccionadas')
    def marcar_como_pagadas(self, request, queryset):
        # list(): se evalúa una sola vez. Si se volviera a consultar después del loop,
        # el filtro pagada=False ya no encontraría nada.
        impagas = list(queryset.filter(pagada=False))
        ya_pagadas = queryset.count() - len(impagas)
        with transaction.atomic():
            for expensa in impagas:
                servicios.registrar_pago(expensa)
        if impagas:
            self.message_user(
                request, f'Se registró el pago de {len(impagas)} expensas.', messages.SUCCESS
            )
        if ya_pagadas:
            self.message_user(
                request, f'{ya_pagadas} ya estaban pagadas y no se modificaron.', messages.WARNING
            )
