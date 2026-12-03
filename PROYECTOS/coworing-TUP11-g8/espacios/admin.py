"""Configuración del panel administrativo nativo para EspacioTrabajo."""

from django.contrib import admin
from .models import EspacioTrabajo


@admin.register(EspacioTrabajo)
class EspacioTrabajoAdmin(admin.ModelAdmin):
    """Administración de espacios de trabajo en Django Admin."""

    list_display = ('codigo', 'nombre', 'tipo', 'piso', 'capacidad', 'tarifa_hora', 'disponible')
    list_filter = ('tipo', 'piso', 'disponible')
    search_fields = ('codigo', 'nombre', 'equipamiento')
