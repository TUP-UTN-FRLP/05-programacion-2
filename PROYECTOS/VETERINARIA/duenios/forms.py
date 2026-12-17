import re
from django import forms
from mascotas.models import Mascota, Raza
from .models import Duenio, PersonaFisica, PersonaJuridica
from .validators import (
    validar_cuit_cuil, validar_dni, validar_nombre_persona, 
    validar_razon_social, limpiar_telefono
)


class LimpiezaDuenioMixin:
    """Reutilizable para normalizar y limpiar campos compartidos"""

    def clean_cuit_cuil(self):
        cuit_raw = self.cleaned_data.get ('cuit_cuil', '')
        cuit_limpio = re.sub(r'[\s-]+', '', cuit_raw)
        validar_cuit_cuil(cuit_limpio)
        return cuit_limpio

    def clean_telefono(self):
           return limpiar_telefono(self.cleaned_data.get('telefono'))

class PersonaFisicaForm(LimpiezaDuenioMixin, forms.ModelForm):
    class Meta:
        model = PersonaFisica
        fields = ['nombre', 'apellido', 'dni', 'cuit_cuil', 'fecha_nacimiento', 'telefono', 'email']
        labels = {
            'nombre' : 'Nombre',
            'apellido' : 'Apellido',
            'dni' : 'DNI',
            'cuit_cuil' : 'CUIT/CUIL',
            'fecha_nacimiento' : 'Fecha de nacimiento', 
            'telefono' : 'Teléfono',
            'email' : 'Correo Electrónico',
        }
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'apellido': forms.TextInput(attrs={'class': 'form-control'}),
            'dni': forms.TextInput(attrs={'class': 'form-control', 'inputmode': 'numeric', 'maxlength': '8'}),
            'cuit_cuil': forms.TextInput(attrs={'class':'form-control', 'inputmode': 'numeric', 'maxlength': '11'}),
            'fecha_nacimiento': forms.DateInput(format='%Y-%m-%d', attrs={'class': 'form-control', 'type': 'date'}),
            'telefono': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
        }

    def clean_nombre(self):
        nombre = re.sub(r'\s+', ' ', self.cleaned_data.get('nombre', '').strip())
        validar_nombre_persona(nombre)
        return nombre.title()

    def clean_apellido(self):
        apellido = re.sub(r'\s+', ' ', self.cleaned_data.get('apellido', '').strip())
        validar_nombre_persona(apellido)
        return apellido.title()

    def clean_dni(self):
        dni_raw = self.cleaned_data.get('dni', '')
        dni_limpio = re.sub(r'[\s.]+', '', dni_raw)
        validar_dni(dni_limpio)
        return dni_limpio

    def clean(self):
        cleaned_data = super().clean()
        dni = cleaned_data.get('dni')
        cuit = cleaned_data.get('cuit_cuil')

        # Comprobar que el DNI coincida con el que está dentro del CUIT/CUIL
        if dni and cuit and len(cuit) == 11:
            dni_en_cuit = cuit[2:10].lstrip('0')
            if dni_en_cuit != dni.lstrip('0'):
                self.add_error('cuit_cuil', 'El CUIT/CUIL no corresponde al DNI cargado.')
        return cleaned_data
    
class PersonaJuridicaForm(LimpiezaDuenioMixin, forms.ModelForm):
    class Meta:
        model = PersonaJuridica
        fields = ['nombre', 'cuit_cuil', 'telefono', 'email']
        labels = {
            'nombre': 'Razón Social / Nombre',
            'cuit_cuil': 'CUIT/CUIL',
            'telefono': 'Teléfono',
            'email': 'Correo Electrónico',
        }     
        widgets = {
             'nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'cuit_cuil': forms.TextInput(attrs={'class': 'form-control', 'inputmode': 'numeric', 'maxlength': '11'}),
            'telefono': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
        }

    def clean_nombre(self):
        nombre = re.sub(r'\s+', ' ', self.cleaned_data.get('nombre', '').strip())
        validar_razon_social(nombre)
        return nombre   


class SuspensionForm(forms.Form):
    motivo = forms.ChoiceField(
        label='Motivo de la suspensión',
        choices=Duenio.MotivoSuspension.choices,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )


class MascotaDelDuenioForm(forms.ModelForm):
    """Alta de una mascota desde la ficha de su dueño."""
    class Meta:
        model = Mascota
        fields = ['nombre', 'raza', 'sexo', 'fecha_nacimiento', 'peso', 'color', 'microchip', 'castrado']
        labels = {
            'fecha_nacimiento': 'Fecha de nacimiento',
            'peso': 'Peso (kg)',
        }
        widgets = {
            'fecha_nacimiento': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'peso': forms.NumberInput(attrs={'step': '0.01', 'min': '0.01'}),
            'microchip': forms.TextInput(attrs={'inputmode': 'numeric'}),
        }

    def __init__(self, *args, duenio=None, **kwargs):
        self.duenio = duenio
        super().__init__(*args, **kwargs)
        self.fields['raza'].queryset = Raza.objects.select_related('especie')
        self.fields['raza'].empty_label = 'Elegí una raza'
        for campo in self.fields.values():
            if isinstance(campo.widget, forms.CheckboxInput):
                campo.widget.attrs['class'] = 'form-check-input'
            elif isinstance(campo.widget, forms.Select):
                campo.widget.attrs['class'] = 'form-select'
            else:
                campo.widget.attrs['class'] = 'form-control'

    def clean(self):
        datos = super().clean()
        # Si algún campo ya tiene error, no comparamos todavía.
        if self.errors or self.duenio is None:
            return datos

        candidata = Mascota(
            nombre=datos.get('nombre'),
            raza=datos.get('raza'),
            sexo=datos.get('sexo'),
            fecha_nacimiento=datos.get('fecha_nacimiento'),
            color=datos.get('color', ''),
            castrado=datos.get('castrado', False),
        )
        if candidata.mascotas_iguales_de(self.duenio).exists():
            raise forms.ValidationError(
                f'{self.duenio} ya tiene una mascota activa con los mismos datos. '
                'Si es la misma, no la cargues de nuevo.'
            )
        return datos
    