from django import forms
from .models import Deporte


class DeporteForm(forms.ModelForm):
    class Meta:
        model = Deporte
        fields = ['nombre']
        labels = {'nombre': 'Nombre del deporte'}
        error_messages = {
            'nombre': {'required': 'El nombre del deporte es obligatorio.'},
        }