from django.contrib import admin
from .models import Alumno


@admin.register(Alumno)
class AlumnoAdmin(admin.ModelAdmin):
    list_display = ('apellido', 'nombre', 'dni', 'telefono', 'estado')
    search_fields = ('nombre', 'apellido', 'dni')
    list_filter = ('estado',)
    readonly_fields = ('id_alumno',)
