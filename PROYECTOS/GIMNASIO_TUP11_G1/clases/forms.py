from django import forms
from datetime import time

from gimnasio.formularios import EstiloBootstrapMixin
from .models import Clase, HORA_MIN, HORA_MAX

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
    class Meta:
        model = Clase
        fields = ['actividad', 'dia', 'horario', 'cupo_maximo']
        labels = {
            'actividad': 'Actividad',
            'dia': 'Día de la semana',
            'cupo_maximo': 'Cupo máximo',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['horario'].choices = _opciones_horarios(INTERVALO_MINUTOS)
        if self.instance.pk and self.instance.horario:
            self.initial['horario'] = f'{self.instance.horario:%H:%M}'

    def clean_horario(self):
        valor = self.cleaned_data['horario']
        h, m = map(int, valor.split(':'))
        return time(h, m)