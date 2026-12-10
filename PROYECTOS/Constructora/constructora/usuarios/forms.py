from django import forms
from .models import Comprador


class CompradorForm(forms.ModelForm):
    """
    Formulario para alta y edición de compradores.
    - Marca los campos obligatorios con asterisco (*) mediante `required_css_class`.
    - Si el comprador ya tiene unidades adjudicadas, deshabilita `nombre` y `dni`
      para preservar la validez documental de los contratos.
    """
    required_css_class = 'required'

    class Meta:
        model = Comprador
        fields = ['nombre', 'dni', 'email', 'telefono', 'notas']
        widgets = {
            'nombre': forms.TextInput(attrs={'placeholder': 'Ej. Martín Ríos'}),
            'dni': forms.TextInput(attrs={'placeholder': 'Ej. 34.812.901'}),
            'email': forms.EmailInput(attrs={'placeholder': 'Ej. martin.rios@gmail.com'}),
            'telefono': forms.TextInput(attrs={'placeholder': 'Ej. +54 9 299 455-1209 (opcional)'}),
            'notas': forms.TextInput(attrs={'placeholder': 'Domicilio legal o notas de contacto (opcional)'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Regla de negocio: con unidades adjudicadas, la identidad no puede modificarse
        if self.instance.pk and self.instance.tiene_unidades:
            self.fields['nombre'].disabled = True
            self.fields['dni'].disabled = True
