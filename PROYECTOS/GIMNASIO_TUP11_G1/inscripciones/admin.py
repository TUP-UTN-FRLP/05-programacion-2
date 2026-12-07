from django.contrib import admin

from .models import Inscripcion


@admin.register(Inscripcion)
class InscripcionAdmin(admin.ModelAdmin):
    list_display = ('socio', 'clase', 'fecha_inscripcion')
    list_filter = ('clase', 'fecha_inscripcion')
    search_fields = ('socio__nombre', 'clase__actividad')
