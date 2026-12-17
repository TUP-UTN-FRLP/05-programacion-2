from django import forms
from .models import Especie, Raza


class EspecieForm(forms.ModelForm):
    class Meta:
        model = Especie
        fields = ['nombre']
        widgets = {
            'nombre': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: canino, Felipe, Ave...',
            }),
        }


class RazaForm(forms.ModelForm):
    class Meta:
        model = Raza
        fields = ['especie', 'nombre']
        widgets = {
            'especie': forms.Select(attrs={'class': 'form-select'}),
            'nombre': forms.TextInput(attrs={
                'class': 'form-control',
                'placerholder': 'Ej: Mestizo, labrador, Siamés...',
            }),
        }