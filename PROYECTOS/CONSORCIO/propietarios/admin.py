from decimal import Decimal

from django import forms
from django.contrib import admin
from django.db.models import Count, Sum

from unidades.models import PORCENTAJE_MAXIMO, Unidad

from .models import Propietario


class UnidadInlineFormSet(forms.BaseInlineFormSet):
    """
    Cada fila del inline valida su porcentaje contra la base por separado, así que
    dos unidades nuevas cargadas juntas podrían pasar de 100% sin que ninguna lo detecte.
    Este clean() valida la suma de todas las filas del formulario a la vez.
    """

    def clean(self):
        super().clean()
        en_formulario = [form.instance.pk for form in self.forms if form.instance.pk]
        resto = Unidad.objects.exclude(pk__in=en_formulario)
        total = resto.aggregate(total=Sum('porcentaje'))['total'] or Decimal('0')
        for form in self.forms:
            datos = getattr(form, 'cleaned_data', None)
            if datos and not datos.get('DELETE'):
                total += datos.get('porcentaje') or Decimal('0')
        if total > PORCENTAJE_MAXIMO:
            raise forms.ValidationError(
                f'Con estos cambios las unidades sumarían {total:.2f}% (máximo 100%).'
            )


class UnidadInline(admin.TabularInline):
    model = Unidad
    formset = UnidadInlineFormSet
    fields = ['piso', 'depto', 'porcentaje']
    extra = 0
    show_change_link = True


@admin.register(Propietario)
class PropietarioAdmin(admin.ModelAdmin):
    list_display = ['nombre', 'dni', 'email', 'usuario', 'cantidad_unidades']
    search_fields = ['nombre', 'dni', 'email', 'usuario__username']
    list_select_related = ['usuario']
    autocomplete_fields = ['usuario']   # buscador de usuarios en vez de un desplegable
    inlines = [UnidadInline]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(cantidad=Count('unidades'))

    @admin.display(description='Unidades', ordering='cantidad')
    def cantidad_unidades(self, propietario):
        return propietario.cantidad
