from django import forms

from gimnasio.formularios import EstiloBootstrapMixin
from .models import Clase


class ClaseForm(EstiloBootstrapMixin, forms.ModelForm):
    class Meta:
        model = Clase
        fields = ['actividad', 'dia', 'horario', 'cupo_maximo']
        labels = {
            'actividad': 'Actividad',
            'dia': 'Día de la semana',
            'horario': 'Horario',
            'cupo_maximo': 'Cupo máximo',
        }
        widgets = {
            'horario': forms.TimeInput(
                format='%H:%M',
                attrs={'type': 'time'}),
        }
