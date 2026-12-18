from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from . import servicios
from .models import Acompanante, Evento, Pago, Pedido, Reserva, Resena


class SoloConsultaAdmin(admin.ModelAdmin):
    """Base de los admin de reservas: se mira, no se crea, no se edita y no se borra.

    Crear o cambiar desde acá se saltearía servicios.py.
    """

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class PagoInline(admin.TabularInline):
    """Pagos de una reserva, solo para mirar (sin el comprobante)."""

    model = Pago
    extra = 0
    exclude = ["comprobante"]
    readonly_fields = ["tipo", "medio", "monto", "fecha", "creado"]

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Evento)
class EventoAdmin(SoloConsultaAdmin):
    """Admin de eventos: solo consulta (se arman y se cancelan desde el menú Eventos)."""

    list_display = ["id", "nombre", "titular", "personas", "ingreso", "egreso"]
    list_filter = ["ingreso"]
    search_fields = ["nombre", "titular__nombre", "titular__documento"]


@admin.register(Acompanante)
class AcompananteAdmin(SoloConsultaAdmin):
    """Admin de acompañantes: solo consulta, para buscar a alguien por nombre o documento."""

    list_display = ["nombre", "documento", "reserva"]
    search_fields = ["nombre", "documento"]


@admin.register(Reserva)
class ReservaAdmin(admin.ModelAdmin):
    """Admin de reservas: consulta y la acción de cancelar (pasa por servicios.py)."""

    list_display = [
        "id", "huesped", "habitacion", "ingreso", "egreso",
        "personas", "total", "forma_pago", "estado", "vence_en", "creada",
    ]
    list_filter = ["estado", "forma_pago", "habitacion", "ingreso"]
    search_fields = ["huesped__nombre", "huesped__documento", "huesped__telefono"]
    date_hierarchy = "ingreso"
    inlines = [PagoInline]
    actions = ["cancelar_reservas"]

    def has_add_permission(self, request):
        """Crear desde el admin se saltearía servicios.py."""
        return False

    def has_delete_permission(self, request, obj=None):
        """La baja de una reserva es cancelarla, no borrarla."""
        return False

    def get_readonly_fields(self, request, obj=None):
        """Ningún campo se edita a mano: todos son de solo lectura."""
        return [campo.name for campo in Reserva._meta.fields]

    @admin.action(description="Cancelar reservas seleccionadas")
    def cancelar_reservas(self, request, queryset):
        """Cancela las reservas que se pueden y avisa cuántas no."""
        canceladas = 0
        omitidas = 0
        for reserva in queryset:
            try:
                servicios.cancelar_reserva(reserva)
                canceladas += 1
            except ValidationError:
                omitidas += 1
        self.message_user(request, f"Se cancelaron {canceladas} reservas.")
        if omitidas:
            self.message_user(
                request,
                f"No se pudieron cancelar {omitidas} reservas (ya canceladas o finalizadas).",
                level=messages.WARNING,
            )


@admin.register(Pago)
class PagoAdmin(SoloConsultaAdmin):
    """Admin de pagos: solo consulta (el comprobante se ve desde la ficha de la reserva)."""

    list_display = ["id", "reserva", "tipo", "medio", "monto", "fecha"]
    list_filter = ["tipo", "medio", "fecha"]
    search_fields = ["reserva__huesped__nombre", "reserva__huesped__documento"]
    exclude = ["comprobante"]


@admin.register(Pedido)
class PedidoAdmin(SoloConsultaAdmin):
    """Admin de pedidos del público: solo consulta (se responden desde "Hoy"). El código secreto no se muestra."""

    list_display = ["id", "nombre", "telefono", "habitacion", "ingreso", "egreso", "estado", "creado"]
    list_filter = ["estado", "habitacion", "ingreso"]
    search_fields = ["nombre", "telefono"]
    exclude = ["codigo"]


@admin.register(Resena)
class ResenaAdmin(SoloConsultaAdmin):
    """Admin de opiniones: solo consulta (se revisan desde el menú del personal)."""

    list_display = ["id", "nombre", "puntaje", "estado", "reserva", "creada"]
    list_filter = ["estado", "puntaje", "creada"]
    search_fields = ["nombre", "texto"]
