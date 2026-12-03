"""Configuración de la aplicación espacios."""

from django.apps import AppConfig


class EspaciosConfig(AppConfig):
    """Configuración del módulo de espacios físicos del coworking."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'espacios'
    verbose_name = 'Espacios de Trabajo'
