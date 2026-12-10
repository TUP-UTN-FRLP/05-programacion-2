from django import forms
from .models import Cancha


class CanchaForm(forms.ModelForm):
    class Meta:
        model = Cancha
        fields = ['numero_cancha', 'deporte', 'cantidad_jugadores', 'precio', 'descripcion', 'sede']
        widgets = {
            'numero_cancha': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'deporte': forms.TextInput(attrs={'class': 'form-control'}),
            'cantidad_jugadores': forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
            'precio': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': 0}),
            'descripcion': forms.TextInput(attrs={'class': 'form-control'}),
            'sede': forms.Select(attrs={'class': 'form-select'}),
        }
        labels = {
            'numero_cancha': 'Número de cancha',
            'deporte': 'Deporte',
            'cantidad_jugadores': 'Cantidad de jugadores',
            'precio': 'Precio',
            'descripcion': 'Descripción',
            'sede': 'Sede',
        }
