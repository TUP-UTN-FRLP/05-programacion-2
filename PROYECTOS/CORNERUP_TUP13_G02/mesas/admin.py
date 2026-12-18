from django.contrib import admin

from mesas.models import ElementoPlano, Mesa


class MesaAdmin(admin.ModelAdmin):
    list_display = ['numero', 'capacidad', 'forma', 'abierta', 'personas', 'ocupada_desde']
    list_filter = ['abierta', 'forma']
    search_fields = ['numero']
    # La ocupación se cambia solo desde el Salón (ubicar_clientes y liberar_mesa),
    # que mantienen sincronizadas las personas, las sillas extra y la hora.
    readonly_fields = ['personas', 'sillas_extra', 'ocupada_desde']


class ElementoPlanoAdmin(admin.ModelAdmin):
    list_display = ['tipo', 'pos_x', 'pos_y', 'ancho', 'alto']
    list_filter = ['tipo']


admin.site.register(Mesa, MesaAdmin)
admin.site.register(ElementoPlano, ElementoPlanoAdmin)
