from django.contrib import admin
from .models import Comprador


# Registro de Comprador en el panel /admin/ de Django
@admin.register(Comprador)
class CompradorAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'dni', 'email', 'telefono')
    search_fields = ('nombre', 'dni', 'email')
