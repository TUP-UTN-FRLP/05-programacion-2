from django.contrib import admin
from .models import Medicamento


@admin.register(Medicamento)
class MedicamentoAdmin(admin.ModelAdmin):

    list_display = (
        'nombre',
        'laboratorio',
        'stock',
        'stock_minimo',
        'stock_bajo'
    )

    search_fields = ('nombre', 'laboratorio')

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return ('stock',)
        return ()