"""Configuración del panel administrativo nativo para el modelo Peticion."""

from django.contrib import admin
from .models import Peticion


@admin.register(Peticion)
class PeticionAdmin(admin.ModelAdmin):
    """Administración de peticiones y consultas en Django Admin."""

    list_display = (
        'id',
        'asunto',
        'tipo',
        'solicitante',
        'espacio',
        'estado',
        'evaluado_por',
        'fecha_creacion',
    )
    list_filter = ('estado', 'tipo', 'fecha_solicitada')
    search_fields = ('asunto', 'descripcion', 'solicitante__username', 'solicitante__dni')
    readonly_fields = ('fecha_creacion', 'fecha_resolucion')
