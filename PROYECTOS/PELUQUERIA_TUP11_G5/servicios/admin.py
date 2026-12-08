from django.contrib import admin

from .models import Estilista, Servicio


@admin.register(Servicio)
class ServicioAdmin(admin.ModelAdmin):
    list_display = ['nombre', 'duracion', 'precio', 'activo', 'cantidad_estilistas']
    list_editable = ['precio', 'activo']
    list_filter = ['activo']
    search_fields = ['nombre']

    @admin.display(description='estilistas')
    def cantidad_estilistas(self, servicio):
        return servicio.estilistas.count()


@admin.register(Estilista)
class EstilistaAdmin(admin.ModelAdmin):
    list_display = ['apellido', 'nombre', 'telefono', 'activo', 'lista_servicios']
    list_filter = ['activo', 'servicios']
    search_fields = ['apellido', 'nombre']
    filter_horizontal = ['servicios']

    @admin.display(description='servicios')
    def lista_servicios(self, estilista):
        return ', '.join(servicio.nombre for servicio in estilista.servicios.all())
