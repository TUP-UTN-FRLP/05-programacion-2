"""Configuración del panel administrativo nativo para la aplicación base."""

from django.contrib import admin
from .models import ConfiguracionEmpresa


@admin.register(ConfiguracionEmpresa)
class ConfiguracionEmpresaAdmin(admin.ModelAdmin):
    """Administración de la configuración institucional de la empresa."""

    list_display = ('nombre_comercial', 'razon_social', 'cuit', 'direccion_sede', 'activa')
    search_fields = ('nombre_comercial', 'razon_social', 'cuit')
    list_filter = ('activa',)
