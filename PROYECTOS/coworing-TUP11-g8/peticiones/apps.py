"""Configuración de la aplicación peticiones."""

from django.apps import AppConfig


class PeticionesConfig(AppConfig):
    """Configuración del módulo de peticiones y consultas de usuarios."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'peticiones'
    verbose_name = 'Peticiones y Consultas'
