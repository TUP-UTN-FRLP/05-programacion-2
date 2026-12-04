"""Configuración del panel de administración nativo para CustomUser."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    """Configuración administrativa para el modelo de usuario personalizado."""

    list_display = (
        'username',
        'first_name',
        'last_name',
        'dni',
        'nivel_jerarquia',
        'is_active',
    )
    list_filter = ('nivel_jerarquia', 'is_staff', 'is_superuser', 'is_active')
    search_fields = ('username', 'first_name', 'last_name', 'dni', 'email')
    ordering = ('-nivel_jerarquia', 'last_name')

    fieldsets = UserAdmin.fieldsets + (
        (
            'Jerarquía y Perfil Coworking',
            {
                'fields': (
                    'dni',
                    'telefono',
                    'empresa_o_profesion',
                    'nivel_jerarquia',
                    'creado_por',
                )
            },
        ),
    )
