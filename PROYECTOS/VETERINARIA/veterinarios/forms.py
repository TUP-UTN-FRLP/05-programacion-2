from django import forms

from .models import Veterinario


class VeterinarioForm(forms.ModelForm):
    password = forms.CharField(
        label='Contraseña',
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'autocomplete': 'new-password'}),
        help_text='Contraseña para el acceso al sistema.',
        required=False,
    )

    class Meta:
        model = Veterinario
        fields = ['nombre', 'apellido', 'dni', 'matricula', 'especialidad']
        widgets = {campo: forms.TextInput(attrs={'class': 'form-control'}) for campo in fields}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk:
            self.fields['password'].required = True

    def save(self, commit=True):
        veterinario = super().save(commit=False)
        clave = self.cleaned_data.get('password')
        if clave:
            veterinario._clave_plana = clave
        if commit:
            veterinario.save()
        return veterinario
