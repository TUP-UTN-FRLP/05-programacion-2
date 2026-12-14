"""Configuración de la aplicación base."""

from django.apps import AppConfig


class BaseConfig(AppConfig):
    """Configuración del módulo institucional base del coworking."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'base'
    verbose_name = 'Institucional y Portada'
