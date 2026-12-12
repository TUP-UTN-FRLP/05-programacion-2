from django.contrib import admin

from .models import Comodidad, Habitacion


@admin.register(Habitacion)
class HabitacionAdmin(admin.ModelAdmin):
    """Admin de habitaciones con acciones de baja y reactivación."""

    list_display = ["numero", "camas", "precio_noche", "activo"]
    list_filter = ["activo", "comodidades"]
    search_fields = ["numero", "descripcion"]
    filter_horizontal = ["comodidades"]
    actions = ["dar_de_baja", "reactivar"]

    def has_delete_permission(self, request, obj=None):
        """No se borra: la baja es lógica (D-05)."""
        return False

    @admin.action(description="Dar de baja las habitaciones seleccionadas")
    def dar_de_baja(self, request, queryset):
        """Usa el método del modelo en cada habitación elegida."""
        for habitacion in queryset:
            habitacion.dar_de_baja()
        self.message_user(request, f"Se dieron de baja {queryset.count()} habitaciones.")

    @admin.action(description="Reactivar las habitaciones seleccionadas")
    def reactivar(self, request, queryset):
        """Reactiva cada habitación elegida."""
        for habitacion in queryset:
            habitacion.reactivar()
        self.message_user(request, f"Se reactivaron {queryset.count()} habitaciones.")


class HabitacionesDeLaComodidadInline(admin.TabularInline):
    """Muestra y asigna, desde la comodidad, en qué habitaciones está."""

    model = Habitacion.comodidades.through
    extra = 0
    verbose_name = "habitación con esta comodidad"
    verbose_name_plural = "habitaciones con esta comodidad"


@admin.register(Comodidad)
class ComodidadAdmin(admin.ModelAdmin):
    """Admin de comodidades con el inline de habitaciones."""

    list_display = ["nombre"]
    search_fields = ["nombre"]
    inlines = [HabitacionesDeLaComodidadInline]
