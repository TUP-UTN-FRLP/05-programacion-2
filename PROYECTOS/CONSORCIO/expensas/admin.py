from django.contrib import admin

from .models import Expensa


@admin.register(Expensa)
class ExpensaAdmin(admin.ModelAdmin):
    list_display = ['unidad', 'mes', 'anio', 'monto', 'estado', 'fecha_pago']
    list_filter = ['pagada', 'anio', 'mes']