from django.contrib import admin

from .models import Cliente


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ['apellido', 'nombre', 'dni', 'telefono', 'email', 'fecha_alta']
    search_fields = ['apellido', 'nombre', 'dni']
    list_filter = ['fecha_alta']
    date_hierarchy = 'fecha_alta'
