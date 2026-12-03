"""Formularios de la aplicación espacios."""

from django import forms
from .models import EspacioTrabajo


class EspacioTrabajoForm(forms.ModelForm):
    """Formulario para el alta o edición de espacios físicos del coworking."""

    class Meta:
        model = EspacioTrabajo
        fields = [
            'codigo',
            'nombre',
            'tipo',
            'piso',
            'capacidad',
            'tarifa_hora',
            'equipamiento',
            'disponible',
        ]
        widgets = {
            'codigo': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'SALA-A01'}),
            'nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'tipo': forms.Select(attrs={'class': 'form-select'}),
            'piso': forms.NumberInput(attrs={'class': 'form-control'}),
            'capacidad': forms.NumberInput(attrs={'class': 'form-control'}),
            'tarifa_hora': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'equipamiento': forms.TextInput(attrs={'class': 'form-control'}),
            'disponible': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
