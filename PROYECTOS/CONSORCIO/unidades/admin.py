from django.contrib import admin

from .models import Unidad


@admin.register(Unidad)
class UnidadAdmin(admin.ModelAdmin):
    list_display = ['__str__', 'porcentaje', 'titular']
    list_filter = ['piso']
    search_fields = ['depto', 'titular__nombre']