from django import forms

from .models import Evento

from asistentes.validadores import validador_dni, validador_nombre


class EventoForm(forms.ModelForm):
    class Meta:
        model = Evento
        fields = ['nombre', 'lugar', 'categoria', 'fecha', 'capacidad', 'precio']
        widgets = {
            'fecha': forms.DateInput(attrs={'type': 'date'}, format='%Y/%m/%d'),
            'imagen': forms.ClearableFileInput(attrs={'accept': 'image/*'}),
        }


class DatosCompraForm(forms.Form):
    nombre = forms.CharField(max_length=100, validators=[validador_nombre])
    apellido = forms.CharField(max_length=100, validators=[validador_nombre])
    dni = forms.CharField(max_length=8, label='DNI', validators=[validador_dni])
    email = forms.EmailField(max_length=50, required=False)
