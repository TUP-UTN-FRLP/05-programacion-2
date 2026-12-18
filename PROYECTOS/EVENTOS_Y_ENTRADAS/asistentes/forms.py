from django import forms

from .models import Asistente


class AsistenteForm(forms.ModelForm):
    class Meta:
        model = Asistente
        fields = ['nombre', 'apellido', 'dni', 'email', 'tipo', 'codigo_vip']
