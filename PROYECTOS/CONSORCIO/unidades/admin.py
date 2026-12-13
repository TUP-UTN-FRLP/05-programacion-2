from django.contrib import admin

from expensas.models import Expensa
from expensas.servicios import deuda_de_unidad

from .models import Unidad


class ExpensaInline(admin.TabularInline):
    model = Expensa
    fields = ['mes', 'anio', 'monto', 'pagada', 'fecha_pago']
    extra = 0
    ordering = ['-anio', '-mes']
    show_change_link = True


@admin.register(Unidad)
class UnidadAdmin(admin.ModelAdmin):
    list_display = ['__str__', 'porcentaje', 'titular', 'deuda']
    list_filter = ['piso']
    list_select_related = ['titular']
    search_fields = ['depto', 'titular__nombre']
    autocomplete_fields = ['titular']
    inlines = [ExpensaInline]

    @admin.display(description='Deuda ($)')
    def deuda(self, unidad):
        return deuda_de_unidad(unidad)
