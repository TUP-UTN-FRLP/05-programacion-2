from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import AdminUserCreationForm

from duenios.validators import validar_dni

from .models import PerfilSeguridad


@admin.register(PerfilSeguridad)
class PerfilSeguridadAdmin(admin.ModelAdmin):
    list_display = ('user', 'intentos_fallidos', 'bloqueado', 'debe_cambiar_clave')
    list_filter = ('bloqueado', 'debe_cambiar_clave')
    search_fields = ['user__username']


class UsuarioDNICreationForm(AdminUserCreationForm):
    """Alta de usuario desde el admin: el nombre de usuario es el DNI.

    Mismo criterio que el login (8 dígitos, sin puntos). Solo aplica al alta:
    los usuarios que ya existen con otro nombre (ej. el superusuario) se
    pueden seguir editando sin problema.
    """

    class Meta(AdminUserCreationForm.Meta):
        fields = ('username', 'first_name', 'last_name')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        campo = self.fields['username']
        campo.label = 'DNI'
        campo.help_text = '8 dígitos, sin puntos. Es el usuario con el que entra.'
        campo.max_length = 8
        campo.widget.attrs.update({'inputmode': 'numeric', 'maxlength': 8})
        campo.validators.append(validar_dni)


class UsuarioAdmin(UserAdmin):
    add_form = UsuarioDNICreationForm
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'first_name', 'last_name',
                       'usable_password', 'password1', 'password2'),
        }),
    )


admin.site.unregister(get_user_model())
admin.site.register(get_user_model(), UsuarioAdmin)
