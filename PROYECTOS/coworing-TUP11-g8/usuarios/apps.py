"""Configuración de la aplicación usuarios."""

from django.apps import AppConfig


class UsuariosConfig(AppConfig):
    """Configuración del módulo de usuarios y control de jerarquías."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'usuarios'
    verbose_name = 'Gestión de Usuarios y Jerarquías'
