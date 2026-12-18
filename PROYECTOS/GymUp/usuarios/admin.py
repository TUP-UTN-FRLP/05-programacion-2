from django.contrib import admin
from .models import Socio, Cuota
# Register your models here.

"""
Emprolijamiento de las tablas con filtros y buscador para el servidor
"""

@admin.register(Socio)
class SocioAdmin(admin.ModelAdmin):
    list_display = ('dni', 'nombre', 'apellido', 'email', 'telefono', 'fecha_nacimiento', 'fecha_alta', 'activo')
    search_fields = ('dni', 'nombre', 'apellido', 'email')
    list_filter = ('activo',)
    ordering = ('apellido', 'nombre')

@admin.register(Cuota)
class CuotaAdmin(admin.ModelAdmin):
    list_display = ('socio', 'periodo', 'monto', 'fecha_vencimiento', 'pagada', 'vencida')
    search_fields = ('socio__dni', 'socio__nombre', 'socio__apellido', 'periodo')
    list_filter = ('pagada', 'periodo')
    ordering = ('fecha_vencimiento',)

    @admin.display(boolean=True, description='Vencida')
    def vencida(self, cuota):
        return cuota.esta_vencida