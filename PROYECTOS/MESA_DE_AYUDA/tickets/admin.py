from django.contrib import admin

from .models import Asignacion, Comentario, Ticket


class ComentarioInline(admin.TabularInline):
    model = Comentario
    extra = 0


class AsignacionInline(admin.TabularInline):
    model = Asignacion
    extra = 0


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ("id", "asunto", "usuario", "categoria", "estado", "asignado_a", "fecha")
    list_filter = ("estado", "categoria", "asignado_a")
    search_fields = ("asunto", "descripcion", "usuario__nombre", "usuario__legajo")
    date_hierarchy = "fecha"
    readonly_fields = ("fecha_asignacion", "fecha_cierre")
    inlines = [AsignacionInline, ComentarioInline]


@admin.register(Comentario)
class ComentarioAdmin(admin.ModelAdmin):
    list_display = ("ticket", "autor", "fecha")
    search_fields = ("texto", "autor__nombre")
