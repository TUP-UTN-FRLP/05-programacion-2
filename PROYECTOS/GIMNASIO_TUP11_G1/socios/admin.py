from django.contrib import admin
from .models import Socio


@admin.action(description='Dar de alta', permissions=['change'])
def dar_de_alta(modeladmin, request, queryset):
    for socio in queryset:
        socio.activo = True
        socio.save()


@admin.action(description='Dar de baja', permissions=['change'])
def dar_de_baja(modeladmin, request, queryset):
    for socio in queryset:
        socio.activo = False
        socio.save()


@admin.register(Socio)
class SocioAdmin(admin.ModelAdmin):
    list_display = ['apellido', 'nombre', 'dni', 'activo', 'usuario']
    list_filter = ['activo']
    search_fields = ['apellido', 'nombre', 'dni']
    readonly_fields = ['usuario']
    actions = [dar_de_alta, dar_de_baja]
