from django.contrib import admin
from .models import Edificio, Unidad


# Registro de modelos en el panel /admin/ de Django para inspección y soporte rápido
@admin.register(Edificio)
class EdificioAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'estado', 'entrega_estimada', 'ultimo_certificado')
    list_filter = ('estado',)
    search_fields = ('nombre', 'ubicacion')


@admin.register(Unidad)
class UnidadAdmin(admin.ModelAdmin):
    list_display = ('identificador', 'codigo', 'edificio', 'comprador', 'precio_usd', 'fecha_inicio_pagos')
    list_filter = ('edificio',)
    search_fields = ('depto', 'tipologia', 'edificio__nombre', 'comprador__nombre')
