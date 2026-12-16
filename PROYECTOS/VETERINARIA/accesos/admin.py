from django.contrib import admin, messages
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import AdminUserCreationForm
from django.core.exceptions import ValidationError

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
    # El listado separa el nombre de la persona de su DNI. El nombre de usuario
    # (que para los clientes es el DNI) no se repite como columna aparte.
    list_display = ('nombre_completo', 'dni', 'email', 'is_staff')
    list_display_links = ('nombre_completo',)
    add_form = UsuarioDNICreationForm
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'first_name', 'last_name',
                       'usable_password', 'password1', 'password2'),
        }),
    )

    def get_queryset(self, request):
        # Evita una consulta por fila al buscar el DNI de la ficha.
        return super().get_queryset(request).select_related('persona_fisica')

    @admin.display(description='Nombre', ordering='last_name')
    def nombre_completo(self, usuario):
        return usuario.get_full_name() or usuario.username

    def has_add_permission(self, request):
        return request.user.is_superuser

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if not change:
            obj.is_staff = True
            obj.save(update_fields=['is_staff'])
            PerfilSeguridad.objects.get_or_create(
                user=obj, defaults={'debe_cambiar_clave': True},
            )
            messages.success(
                request,
                f'Se creó el usuario «{obj.username}» como personal (recepcionista) con acceso al sistema.',
            )

    @admin.display(description='DNI', ordering='username')
    def dni(self, usuario):
        """DNI de la ficha vinculada; si no hay, el usuario si es un DNI.

        Un usuario de administración (ej. "neilen") no tiene DNI: se muestra "-".
        """
        ficha = getattr(usuario, 'persona_fisica', None)
        if ficha is not None:
            return ficha.dni
        try:
            validar_dni(usuario.username)
        except ValidationError:
            return '-'
        return usuario.username


admin.site.unregister(get_user_model())
admin.site.register(get_user_model(), UsuarioAdmin)
