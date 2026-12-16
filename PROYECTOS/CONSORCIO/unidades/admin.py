from django import forms
from django.contrib import admin

from expensas.forms import ExpensaAdminForm
from expensas.models import Expensa
from expensas.servicios import deuda_de_unidad
from inquilinos.models import Inquilino
from inquilinos.servicios import con_inquilino_activo

from .models import Unidad


class ExpensaInline(admin.TabularInline):
    """
    Mismas reglas que ExpensaAdmin (ExpensaAdminForm). can_delete = False: las
    expensas se borran desde su propia pantalla (protege las pagadas y las que
    tienen cupones).
    """
    model = Expensa
    form = ExpensaAdminForm
    can_delete = False
    fields = ['mes', 'anio', 'monto', 'pagada', 'fecha_pago']
    extra = 0
    ordering = ['-anio', '-mes']
    show_change_link = True


class InquilinoInlineFormSet(forms.BaseInlineFormSet):
    """
    La restricción "un inquilino activo por unidad" se valida fila por fila contra la
    base; si en un mismo guardado se marcan dos filas como activas, ninguna lo ve y
    la base rechazaría el INSERT/UPDATE (error 500). Acá se controla el conjunto.
    """

    def clean(self):
        super().clean()
        activos = [
            form for form in self.forms
            if getattr(form, 'cleaned_data', None)
            and not form.cleaned_data.get('DELETE')
            and form.cleaned_data.get('activo')
        ]
        if len(activos) > 1:
            raise forms.ValidationError('La unidad ya tiene un inquilino activo.')


class InquilinoInline(admin.TabularInline):
    model = Inquilino
    formset = InquilinoInlineFormSet
    fields = ['nombre', 'dni', 'email', 'telefono', 'usuario', 'activo', 'fecha_alta']
    readonly_fields = ['fecha_alta']
    autocomplete_fields = ['usuario']
    extra = 0
    show_change_link = True


@admin.register(Unidad)
class UnidadAdmin(admin.ModelAdmin):
    list_display = ['__str__', 'porcentaje', 'titular', 'inquilino', 'deuda']
    list_filter = ['piso']
    list_select_related = ['titular']
    search_fields = ['depto', 'titular__nombre']
    autocomplete_fields = ['titular']
    inlines = [InquilinoInline, ExpensaInline]

    def get_queryset(self, request):
        return con_inquilino_activo(super().get_queryset(request))

    @admin.display(description='Inquilino')
    def inquilino(self, unidad):
        activo = unidad.inquilino_activo
        return activo.nombre if activo else '—'

    @admin.display(description='Deuda ($)')
    def deuda(self, unidad):
        return deuda_de_unidad(unidad)
