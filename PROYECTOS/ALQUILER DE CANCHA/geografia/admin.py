from django.contrib import admin
from .models import Locacion, Provincia, Ciudad, Pais

@admin.register(Locacion)
class LocacionAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'direccion', 'ciudad')
    search_fields = ('nombre',)
    list_filter = ('ciudad',)
    ordering = ('nombre',)

@admin.register(Provincia)
class ProvinciaAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'pais')
    search_fields = ('nombre', 'pais__nombre')
    list_filter = ('pais',)
    ordering = ('nombre',)

@admin.register(Ciudad)
class CiudadAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'provincia')
    search_fields = ('nombre', 'provincia')
    list_filter = ('provincia',)
    ordering = ('nombre',)

@admin.register(Pais)
class PaisAdmin(admin.ModelAdmin):
    list_display = ('nombre',)
    search_fields = ('nombre',)
    ordering = ('nombre',)
