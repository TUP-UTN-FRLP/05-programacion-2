from decimal import Decimal

from django import forms

from consorcio.formularios import EstiloBootstrapMixin

from .models import MESES, Expensa


class ExpensaForm(EstiloBootstrapMixin, forms.ModelForm):
    class Meta:
        model = Expensa
        fields = ['unidad', 'mes', 'anio', 'monto']
        labels = {
            'unidad': 'Unidad',
            'mes': 'Mes',
            'anio': 'Año',
            'monto': 'Monto ($)',
        }
        widgets = {
            'anio': forms.NumberInput(attrs={'min': 2000}),
            'monto': forms.NumberInput(attrs={'step': '0.01', 'min': '0.01'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['unidad'].empty_label = 'Seleccioná una unidad'
        self.fields['unidad'].label_from_instance = (
            lambda unidad: f'{unidad} - {unidad.titular.nombre}'
        )

class GenerarExpensasForm(EstiloBootstrapMixin, forms.Form):
    mes = forms.TypedChoiceField(label='Mes', choices=MESES, coerce=int)
    anio = forms.IntegerField(
        label='Año', min_value=2000, widget=forms.NumberInput(attrs={'min': 2000})
    )
    gasto_total = forms.DecimalField(
        label='Gasto total del edificio ($)',
        max_digits=10,
        decimal_places=2,
        min_value=Decimal('0.01'),
        widget=forms.NumberInput(attrs={'step': '0.01', 'min': '0.01'}),
        help_text='Se reparte entre las unidades según su porcentaje.',
    )
