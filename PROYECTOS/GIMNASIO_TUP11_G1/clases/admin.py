from django.contrib import admin

from .forms import ClaseForm

from .models import Clase


@admin.register(Clase)
class ClaseAdmin(admin.ModelAdmin):
    form = ClaseForm
    list_display = [
        'actividad', 'get_dias_display', 'horario', 'cupo_maximo',
        'nombre_entrenador',
    ]
    list_filter = ['dias']
    search_fields = ['actividad']
