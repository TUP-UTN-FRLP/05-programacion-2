import re
from django import forms
from mascotas.models import Mascota, Raza
from .models import Duenio, PersonaFisica, PersonaJuridica


class PersonaFisicaForm(forms.ModelForm):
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

    def clean_dni(self):
        dni = self.cleaned_data.get('dni', '').strip()
        if not re.fullmatch(r'\d{7,8}', dni):
            raise forms.ValidationError('El DNI debe contener entre 7 y 8 dígitos numéricos, sin puntos ni espacios')
        return dni 


class PersonaJuridicaForm(forms.ModelForm):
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

    def clean_cuit_cuil(self):
        cuit_cuil = self.cleaned_data.get('cuit_cuil', '').strip()
        if not re.fullmatch(r'\d{11}', cuit_cuil):
            raise forms.ValidationError("El CUIT debe contener exactamente 11 dígitos numéricos, sin guiones ni espacios.")
        return cuit_cuil    


class SuspensionForm(forms.Form):
    motivo = forms.ChoiceField(
        label='Motivo de la suspensión',
        choices=Duenio.MotivoSuspension.choices,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )


class MascotaDelDuenioForm(forms.ModelForm):
    """Alta de una mascota desde la ficha de su dueño.

    El dueño no se elige acá: lo pone la vista (queda como responsable principal).
    """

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

    def __init__(self, *args, **kwargs):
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
