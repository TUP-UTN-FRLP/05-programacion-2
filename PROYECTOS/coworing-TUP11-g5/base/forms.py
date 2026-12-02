"""Formularios de la aplicación base para datos institucionales."""

from django import forms
from .models import ConfiguracionEmpresa


class ConfiguracionEmpresaForm(forms.ModelForm):
    """Formulario de administración para los datos institucionales del coworking."""

    class Meta:
        model = ConfiguracionEmpresa
        fields = [
            'nombre_comercial',
            'razon_social',
            'cuit',
            'eslogan_bienvenida',
            'descripcion_institucional',
            'direccion_sede',
            'telefono_contacto',
            'email_institucional',
            'hora_apertura',
            'hora_cierre',
            'activa',
        ]
        widgets = {
            'nombre_comercial': forms.TextInput(attrs={'class': 'form-control'}),
            'razon_social': forms.TextInput(attrs={'class': 'form-control'}),
            'cuit': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '30-71234567-9'}),
            'eslogan_bienvenida': forms.TextInput(attrs={'class': 'form-control'}),
            'descripcion_institucional': forms.Textarea(attrs={'class': 'form-control', 'rows': 4}),
            'direccion_sede': forms.TextInput(attrs={'class': 'form-control'}),
            'telefono_contacto': forms.TextInput(attrs={'class': 'form-control'}),
            'email_institucional': forms.EmailInput(attrs={'class': 'form-control'}),
            'hora_apertura': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'hora_cierre': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'activa': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class MensajeBienvenidaForm(forms.ModelForm):
    """Formulario exclusivo para que el Superadministrador edite los textos de bienvenida."""

    class Meta:
        model = ConfiguracionEmpresa
        fields = [
            'nombre_comercial',
            'eslogan_bienvenida',
            'descripcion_institucional',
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
        }
