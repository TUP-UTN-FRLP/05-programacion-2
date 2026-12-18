from django.contrib import admin

from .models import Huesped


@admin.register(Huesped)
class HuespedAdmin(admin.ModelAdmin):
    """Admin de huéspedes con acciones de baja y reactivación."""

    list_display = ["nombre", "documento", "pais", "telefono", "email", "tiene_alergias", "activo"]
    list_filter = ["activo", "pais"]
    search_fields = ["nombre", "documento", "telefono"]
    actions = ["dar_de_baja", "reactivar"]

    def has_delete_permission(self, request, obj=None):
        """No se borra: la baja es lógica (D-05)."""
        return False

    @admin.action(description="Dar de baja los huéspedes seleccionados")
    def dar_de_baja(self, request, queryset):
        """Usa el método del modelo en cada huésped elegido."""
        for huesped in queryset:
            huesped.dar_de_baja()
        self.message_user(request, f"Se dieron de baja {queryset.count()} huéspedes.")

    @admin.action(description="Reactivar los huéspedes seleccionados")
    def reactivar(self, request, queryset):
        """Reactiva cada huésped elegido."""
        for huesped in queryset:
            huesped.reactivar()
        self.message_user(request, f"Se reactivaron {queryset.count()} huéspedes.")
