from django.contrib import admin
from .models import Edificio, Pago, Unidad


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


@admin.register(Pago)
class PagoAdmin(admin.ModelAdmin):
    list_display = ('unidad', 'numero_cuota', 'fecha_pago', 'monto_usd')
    list_filter = ('unidad__edificio',)
    search_fields = ('unidad__edificio__nombre', 'unidad__depto')
