from django import forms
from datetime import time
from django.core.exceptions import ValidationError

from gimnasio.formularios import EstiloBootstrapMixin, ayudar
from .models import Actividad, Clase, HORA_MIN, HORA_MAX, Dia, DiaSemana

INTERVALO_MINUTOS = 30


def _opciones_horarios(paso_minutos=INTERVALO_MINUTOS):
    '''Genera horarios predefinidos con un intervalo de tempo preestablecido.'''
    inicio_min = HORA_MIN.hour * 60 + HORA_MIN.minute
    fin_min = HORA_MAX.hour * 60 + HORA_MAX.minute
    horarios = []

    for total_min in range(inicio_min, fin_min + 1, paso_minutos):
        h, m = divmod(total_min, 60)
        valor = f'{h:02d}:{m:02d}'
        horarios.append((valor, valor))
    return horarios


class ClaseForm(EstiloBootstrapMixin, forms.ModelForm):
    horario = forms.ChoiceField(
        choices=[],
        label='Horario',
        )
    dias = forms.ModelMultipleChoiceField(
        queryset=Dia.objects.all(),
        widget=forms.CheckboxSelectMultiple,
        label='Días de la semana',
        error_messages={'required': 'Seleccioná al menos un día.'},
    )

    fields_order = ['actividad', 'dias', 'horario', 'cupo_maximo']

    class Meta:
        model = Clase
        fields = ['actividad', 'dias','horario', 'cupo_maximo']
        labels = {
            'actividad': 'Actividad',
            'cupo_maximo': 'Cupo máximo',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['dias'].widget.attrs['class'] = 'd-flex flex-wrap gap-3 border rounded p-2 bg-white'
        self.fields['actividad'].choices = [
            ('', 'Elegí una actividad'), *Actividad.choices
        ]
        self.fields['horario'].choices = _opciones_horarios(INTERVALO_MINUTOS)

        ayudar(self, {'cupo_maximo': 'De 1 a 20 lugares'}, {
            'dias': 'Podés marcar varios. Quien se inscribe, va todos '
                    'esos días.',
            'cupo_maximo': 'Cuando se llena, nadie más se puede inscribir.',
        })

        if self.instance.pk and self.instance.horario:
            self.initial['horario'] = f'{self.instance.horario:%H:%M}'

    def clean_horario(self):
        valor = self.cleaned_data['horario']
        h, m = map(int, valor.split(':'))
        return time(h, m)

    def clean(self):
        cleaned_data = super().clean()
        actividad = cleaned_data.get('actividad')
        dias = cleaned_data.get('dias')
        horario = cleaned_data.get('horario')

        if actividad and dias and horario:
            qs = Clase.objects.filter(
                actividad=actividad,
                dias__in=dias,
                horario=horario,
            ).distinct()
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                dias_superpuestos = Dia.objects.filter(clases__in=qs, pk__in=dias).distinct()
                duplicados = ', '.join(str(d) for d in dias_superpuestos)
                raise ValidationError(
                    f'Ya existe {actividad} a las {horario:%H:%M}'
                    f' los días: {duplicados}.'
                )

        return cleaned_data
