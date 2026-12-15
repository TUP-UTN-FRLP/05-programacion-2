import re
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
            'nombre': forms.TextInput(attrs={
                'placeholder': 'Ej. Martín Ríos o Estudio Neuquén S.R.L.',
                'data-no-digits': '1',
            }),
            'dni': forms.TextInput(attrs={'placeholder': 'Ej. 34.812.901 o 30-71548290-4'}),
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

    def clean_nombre(self):
        nombre = self.cleaned_data['nombre'].strip()
        if any(ch.isdigit() for ch in nombre):
            raise forms.ValidationError('El nombre o razón social no puede contener números.')
        return nombre

    def clean_dni(self):
        dni = self.cleaned_data['dni'].strip()
        limpio = re.sub(r'[\.\-\s]', '', dni)
        if not limpio.isdigit():
            raise forms.ValidationError('El DNI o CUIT solo puede contener números, puntos o guiones.')

        if len(limpio) in (7, 8):
            return dni

        if len(limpio) == 11:
            pesos = (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)
            suma = sum(int(d) * p for d, p in zip(limpio[:10], pesos))
            resto = suma % 11
            verificador = 0 if resto == 0 else (9 if resto == 1 else 11 - resto)
            if int(limpio[10]) != verificador:
                raise forms.ValidationError('El CUIT ingresado no es válido (dígito verificador incorrecto).')
            return dni

        raise forms.ValidationError('Ingresá un DNI válido (7 u 8 dígitos) o un CUIT válido (11 dígitos).')
