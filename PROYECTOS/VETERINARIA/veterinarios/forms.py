from django import forms

from .models import Veterinario


class VeterinarioForm(forms.ModelForm):
    class Meta:
        model = Veterinario
        # La cuenta de usuario se asocia desde el panel de administración.
        fields = ['nombre', 'apellido', 'matricula', 'especialidad']
        widgets = {campo: forms.TextInput(attrs={'class': 'form-control'}) for campo in fields}
