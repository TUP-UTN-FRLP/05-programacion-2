from django.contrib import admin

from .models import Aviso


@admin.register(Aviso)
class AvisoAdmin(admin.ModelAdmin):
    list_display = ['titulo', 'tipo', 'fecha']
    list_filter = ['tipo']

    def has_add_permission(self, request):
        # Los avisos se envían desde Gestión, que crea las notificaciones
        return False
