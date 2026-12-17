from django import forms
from django.forms import formset_factory

from productos.models import VarianteProducto

from .models import Venta


class VentaForm(forms.ModelForm):
    class Meta:
        model = Venta
        fields = ('medio_pago',)
        labels = {'medio_pago': 'Medio de pago'}


class DetalleVentaForm(forms.Form):
    variante = forms.ModelChoiceField(
        queryset=VarianteProducto.objects.filter(producto__activo=True).select_related('producto'),
        label='Variante',
        empty_label='Seleccioná una variante',
    )
    cantidad = forms.IntegerField(min_value=1, label='Cantidad')


DetalleVentaFormSet = formset_factory(DetalleVentaForm, extra=3, max_num=30, validate_max=True)
