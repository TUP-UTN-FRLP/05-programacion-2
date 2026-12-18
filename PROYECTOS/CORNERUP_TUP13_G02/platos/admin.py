from django.contrib import admin
from .models import OpcionPlato, Plato


class OpcionPlatoInline(admin.TabularInline):
    model = OpcionPlato
    extra = 0


@admin.register(Plato)
class PlatoAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'categoria', 'precio', 'activo')
    list_filter = ('categoria', 'activo')
    search_fields = ('nombre', 'descripcion')
    list_editable = ('precio', 'activo')
    ordering = ('categoria', 'nombre')
    inlines = [OpcionPlatoInline]
