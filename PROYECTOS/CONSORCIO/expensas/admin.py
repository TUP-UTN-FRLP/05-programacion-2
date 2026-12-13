from django.contrib import admin, messages
from django.db import transaction

from . import servicios
from .models import Expensa


@admin.register(Expensa)
class ExpensaAdmin(admin.ModelAdmin):
    list_display = ['unidad', 'titular', 'periodo', 'monto', 'pagada', 'fecha_pago']
    list_filter = ['pagada', 'anio', 'mes']
    list_select_related = ['unidad__titular']
    search_fields = ['unidad__depto', 'unidad__titular__nombre']
    autocomplete_fields = ['unidad']
    list_per_page = 50
    actions = ['marcar_como_pagadas']

    @admin.display(description='Titular', ordering='unidad__titular__nombre')
    def titular(self, expensa):
        return expensa.unidad.titular.nombre

    @admin.display(description='Período', ordering='anio')
    def periodo(self, expensa):
        return f'{expensa.mes:02d}/{expensa.anio}'

    @admin.action(description='Marcar como pagadas las expensas seleccionadas')
    def marcar_como_pagadas(self, request, queryset):
        # list(): se evalúa una sola vez. Si se volviera a consultar después del loop,
        # el filtro pagada=False ya no encontraría nada.
        impagas = list(queryset.filter(pagada=False))
        ya_pagadas = queryset.count() - len(impagas)
        with transaction.atomic():
            for expensa in impagas:
                servicios.registrar_pago(expensa)
        if impagas:
            self.message_user(
                request, f'Se registró el pago de {len(impagas)} expensas.', messages.SUCCESS
            )
        if ya_pagadas:
            self.message_user(
                request, f'{ya_pagadas} ya estaban pagadas y no se modificaron.', messages.WARNING
            )
