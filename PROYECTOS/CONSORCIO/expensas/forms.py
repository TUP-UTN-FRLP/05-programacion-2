from django import forms
from django.core.exceptions import ValidationError

from consorcio.formularios import EstiloBootstrapMixin

from . import servicios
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

    def clean(self):
        datos = super().clean()
        unidad, mes, anio = datos.get('unidad'), datos.get('mes'), datos.get('anio')
        if unidad and mes and anio:
            try:
                # Al editar, la propia expensa no cuenta como duplicado.
                servicios.validar_periodo_libre(unidad, mes, anio, excluir_pk=self.instance.pk)
            except ValidationError as error:
                # El error va en "mes": así Django no repite la validación de la
                # UniqueConstraint con su mensaje genérico (saltea los campos con error).
                self.add_error('mes', error)
        return datos

class GenerarExpensasForm(EstiloBootstrapMixin, forms.Form):
    """El período a generar. El gasto total sale de la suma de sus Gastos."""
    mes = forms.TypedChoiceField(label='Mes', choices=MESES, coerce=int)
    anio = forms.IntegerField(
        label='Año', min_value=2000, widget=forms.NumberInput(attrs={'min': 2000})
    )
