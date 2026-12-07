"""Formularios de la aplicación base para datos institucionales."""

from django import forms
from .models import ConfiguracionEmpresa


class ConfiguracionInstitucionalForm(forms.ModelForm):
    """
    Formulario exclusivo del Superadministrador para editar los textos de
    bienvenida de la portada, los datos de contacto y el horario de atención.
    """

    class Meta:
        model = ConfiguracionEmpresa
        fields = [
            'nombre_comercial',
            'eslogan_bienvenida',
            'descripcion_institucional',
            'direccion_sede',
            'telefono_contacto',
            'email_institucional',
            'hora_apertura',
            'hora_cierre',
        ]
        widgets = {
            'nombre_comercial': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: NexoWork Hub La Plata',
            }),
            'eslogan_bienvenida': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Eslogan o frase principal de bienvenida',
            }),
            'descripcion_institucional': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 5,
                'placeholder': 'Descripción institucional detallada de la empresa y sus espacios',
            }),
            'direccion_sede': forms.TextInput(attrs={'class': 'form-control'}),
            'telefono_contacto': forms.TextInput(attrs={'class': 'form-control'}),
            'email_institucional': forms.EmailInput(attrs={'class': 'form-control'}),
            'hora_apertura': forms.TimeInput(format='%H:%M', attrs={'class': 'form-control', 'type': 'time'}),
            'hora_cierre': forms.TimeInput(format='%H:%M', attrs={'class': 'form-control', 'type': 'time'}),
        }
