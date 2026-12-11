from django.contrib import admin

from .models import Cliente


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ('apellido', 'nombre', 'dni', 'telefono', 'ciudad', 'ciudad_actual')
    list_filter = ('ciudad',)
    search_fields = ('apellido', 'nombre', 'dni')
    raw_id_fields = ('usuario',)
    list_select_related = ('ciudad__provincia__pais', 'ciudad_actual__provincia__pais')
