from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from consorcio.formularios import EstiloBootstrapMixin

from . import servicios
from .models import MESES, Expensa, Gasto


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


class PeriodoForm(EstiloBootstrapMixin, forms.Form):
    """Mes y año: para elegir qué período mirar (Gastos, Generar expensas)."""
    mes = forms.TypedChoiceField(label='Mes', choices=MESES, coerce=int)
    anio = forms.IntegerField(
        label='Año', min_value=2000, widget=forms.NumberInput(attrs={'min': 2000})
    )


class SelectorPeriodoForm(EstiloBootstrapMixin, forms.Form):
    """
    Los selects del navegador de período (GET). El año es un select con unos años
    alrededor del elegido y del actual. Los valores van como texto ('2027'): con
    el separador de miles, un número se dibujaría '2.027'.
    """
    mes = forms.TypedChoiceField(label='Mes', choices=MESES, coerce=int)
    anio = forms.TypedChoiceField(label='Año', coerce=int)

    def __init__(self, mes, anio, hoy=None):
        super().__init__(initial={'mes': mes, 'anio': anio})
        hoy = hoy or timezone.localdate()
        anios = range(min(anio, hoy.year) - 2, max(anio, hoy.year) + 2)
        self.fields['anio'].choices = [(str(a), str(a)) for a in anios]
        self.fields['mes'].widget.attrs['data-autoenviar'] = ''
        self.fields['anio'].widget.attrs['data-autoenviar'] = ''


def periodo_elegido(datos):
    """
    (mes, anio) que viene en la URL (?mes=3&anio=2026), si es válido;
    si no viene o es inválido, el mes actual.
    """
    form = PeriodoForm(datos)
    if 'mes' in datos and form.is_valid():
        return form.cleaned_data['mes'], form.cleaned_data['anio']
    hoy = timezone.localdate()
    return hoy.month, hoy.year


class GenerarExpensasForm(PeriodoForm):
    """El período a generar. El gasto total sale de la suma de sus Gastos."""


class GastoAdminForm(forms.ModelForm):
    """
    Lo usa el admin de Django (y, con estilos, la pantalla de Gastos). Las reglas
    van en clean(): un error acá se ve como mensaje en el formulario.
    """

    class Meta:
        model = Gasto
        fields = ['mes', 'anio', 'categoria', 'descripcion', 'monto']

    def clean(self):
        datos = super().clean()
        try:
            # Al editar: el período GUARDADO tiene que estar abierto...
            servicios.validar_gasto_modificable(self.instance)
            # ...y también el período nuevo.
            if datos.get('mes') and datos.get('anio'):
                servicios.validar_periodo_abierto(datos['mes'], datos['anio'])
        except ValidationError as error:
            self.add_error(None, error)
        return datos


class GastoForm(EstiloBootstrapMixin, GastoAdminForm):
    class Meta(GastoAdminForm.Meta):
        labels = {'monto': 'Monto ($)'}
        widgets = {
            'anio': forms.NumberInput(attrs={'min': 2000}),
            'monto': forms.NumberInput(attrs={'step': '0.01', 'min': '0.01'}),
        }
        help_texts = {'descripcion': 'Obligatoria si la categoría es "Otros".'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['categoria'].choices = [('', 'Seleccioná una categoría')] + Gasto.Categoria.choices


class ExpensaAdminForm(forms.ModelForm):
    """
    Para ExpensaAdmin y para el inline de expensas de Unidad. clean() aplica las
    reglas de servicios.validar_cambios_expensa: una pagada no cambia nada y una
    con detalle no cambia unidad, período ni monto. Si no se tocó nada
    (changed_data vacío), no hay error: se puede guardar la unidad tranquilo.
    """

    class Meta:
        model = Expensa
        fields = ['unidad', 'mes', 'anio', 'monto', 'pagada', 'fecha_pago']

    def clean(self):
        datos = super().clean()
        try:
            servicios.validar_cambios_expensa(self.instance, self.changed_data)
        except ValidationError as error:
            self.add_error(None, error)
        return datos
