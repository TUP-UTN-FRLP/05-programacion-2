"""
Portal del propietario: solo lectura y solo sus datos.

Todas las consultas parten de expensas_de_propietario(self.propietario), nunca de
Expensa.objects.all(): una expensa de otro propietario no existe para esta vista
(el detalle de una ajena da 404, no 403, así no se revela que existe).
"""
from django.views.generic import DetailView, ListView, TemplateView

from consorcio.permisos import SoloPropietarioMixin
from expensas import servicios


class MiCuentaView(SoloPropietarioMixin, TemplateView):
    template_name = 'portal/mi_cuenta.html'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        propietario = self.propietario
        unidades = list(propietario.unidades.all())
        for unidad in unidades:
            unidad.deuda = servicios.deuda_de_unidad(unidad)
        expensas = servicios.expensas_de_propietario(propietario)
        impagas = expensas.filter(pagada=False)
        contexto.update({
            'propietario': propietario,
            'unidades': unidades,
            'deuda_total': servicios.sumar_montos(impagas),
            'cantidad_impagas': impagas.count(),
            'ultimas': expensas[:5],
        })
        return contexto


class MisExpensasView(SoloPropietarioMixin, ListView):
    template_name = 'portal/mis_expensas.html'
    context_object_name = 'expensas'

    def get_queryset(self):
        expensas = servicios.expensas_de_propietario(self.propietario)
        return servicios.filtrar_por_estado(expensas, self.request.GET.get('estado'))

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['estado'] = self.request.GET.get('estado', '')
        return contexto


class MiExpensaView(SoloPropietarioMixin, DetailView):
    template_name = 'portal/mi_expensa.html'
    context_object_name = 'expensa'

    def get_queryset(self):
        # get_object() busca el pk DENTRO de este queryset: si es de otro -> 404
        return servicios.expensas_de_propietario(self.propietario)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['deuda_unidad'] = servicios.deuda_de_unidad(self.object.unidad)
        return contexto
