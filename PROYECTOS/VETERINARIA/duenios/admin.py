from django.contrib import admin
from accesos.admin_mixins import AccesoPortalAdminMixin
from .models import Duenio, PersonaFisica, PersonaJuridica
from django.db.models.functions import Coalesce, Lower


@admin.register(Duenio)
class DuenioAdmin(admin.ModelAdmin):
    # Necesario para buscar dueños con autocomplete desde Mascota.
    # Busca por nombre, DNI (fisica) o CUIT/CUIL.
    search_fields = ['nombre', 'personafisica__apellido', 'personafisica__dni', 'cuit_cuil']
    list_display = ('__str__', 'activo')

    def get_queryset(self, request):
        # Evita una consulta por fila al armar el texto "Apellido, Nombre (DNI ...)".
        return super().get_queryset(request).select_related('personafisica', 'personajuridica')

    def get_ordering(self, request):
        # Orden de la A a la Z: apellido (persona física) o razón social (jurídica),
        # y después el nombre.
        return [Lower(Coalesce('personafisica__apellido', 'nombre')), Lower('nombre')]   
   
    def has_add_permission(self, request):
        # Las altas se hacen como persona fisica o juridica.
        return False


@admin.register(PersonaFisica)
class PersonaFisicaAdmin(AccesoPortalAdminMixin, admin.ModelAdmin):
    list_display = ('apellido', 'nombre', 'dni', 'telefono', 'direccion', 'activo')
    list_filter = ('activo',)
    search_fields = ['nombre', 'apellido', 'dni']
    fieldsets = (
        ('Datos personales', {
            'fields': ('apellido', 'nombre', 'dni', 'cuit_cuil', 'fecha_nacimiento')
        }),
        ('Contacto y acceso', {
            'fields': ('email', 'telefono', 'direccion', 'user')
        }),
        ('Estado y suspension', {
            'fields': ('activo', 'fecha_suspension', 'motivo_suspension'),
            'classes': ('collapse',),
        }),
    )


@admin.register(PersonaJuridica)
class PersonaJuridicaAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'cuit_cuil', 'telefono', 'direccion', 'activo')
    list_filter = ('activo',)
    search_fields = ['nombre', 'cuit_cuil']
    fieldsets = (
        ('Datos de la organizacion', {
            'fields': ('nombre', 'cuit_cuil', 'email', 'telefono', 'direccion')
        }),
        ('Estado y suspension', {
            'fields': ('activo', 'fecha_suspension', 'motivo_suspension'),
            'classes': ('collapse',),
        }),
    )

