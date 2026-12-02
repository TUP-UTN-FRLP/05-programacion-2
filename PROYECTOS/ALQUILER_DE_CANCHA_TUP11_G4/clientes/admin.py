from django.contrib import admin
from clientes.models import Cliente


@admin.register(Cliente)
class AdminCliente(admin.ModelAdmin):
    list_display = ["nombre", "dni", "telefono", "creado_en"]
    search_fields = ["nombre", "dni", "telefono"]
    list_filter = ["creado_en"]
    readonly_fields = ["creado_en"]
    ordering = ["nombre"]
