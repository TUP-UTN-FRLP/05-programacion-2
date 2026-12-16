from django import forms
from django.contrib import admin, messages

from .models import Veterinario


class VeterinarioAdminForm(forms.ModelForm):
    password = forms.CharField(
        label='Contraseña',
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
        help_text='Contraseña para el acceso al sistema.',
        required=False,
    )

    class Meta:
        model = Veterinario
        fields = ['nombre', 'apellido', 'dni', 'matricula', 'especialidad']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Solo obligatoria al crear; al editar es opcional.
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


@admin.register(Veterinario)
class VeterinarioAdmin(admin.ModelAdmin):
    form = VeterinarioAdminForm
    list_display = ('apellido', 'nombre', 'dni', 'matricula', 'especialidad', 'user')
    search_fields = ['apellido', 'nombre', 'matricula', 'dni']

    def get_fieldsets(self, request, obj=None):
        campos = ['nombre', 'apellido', 'dni', 'matricula', 'especialidad']
        fieldsets = [(None, {'fields': campos})]
        if obj is None:
            fieldsets.append(('Acceso al sistema', {'fields': ('password',)}))
        return fieldsets

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not change:
            self.message_user(
                request,
                f'Se creó el usuario «{obj.user.username}» con acceso de staff.',
                messages.SUCCESS,
            )