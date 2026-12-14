from django.contrib import admin

from .models import Inquilino, Invitacion


@admin.register(Inquilino)
class InquilinoAdmin(admin.ModelAdmin):
    list_display = ['nombre', 'usuario', 'unidad', 'activo', 'fecha_alta']
    list_filter = ['activo']
    list_select_related = ['unidad', 'usuario']
    search_fields = ['nombre', 'dni', 'email', 'usuario__username']
    autocomplete_fields = ['usuario', 'unidad']
    readonly_fields = ['fecha_alta']


@admin.register(Invitacion)
class InvitacionAdmin(admin.ModelAdmin):
    list_display = ['codigo', 'unidad', 'creada_por', 'creada', 'vence', 'vigente', 'usada_por']
    list_select_related = ['unidad', 'creada_por', 'usada_por']
    search_fields = ['codigo', 'unidad__depto']
    # El código lo genera el sistema (secrets) y no se edita; vencimiento y uso tampoco.
    readonly_fields = ['codigo', 'creada', 'vence', 'usada_por']

    @admin.display(boolean=True, description='Vigente')
    def vigente(self, invitacion):
        return invitacion.vigente
