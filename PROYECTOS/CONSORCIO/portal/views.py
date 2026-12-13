"""
Portal de propietarios e inquilinos.

Todas las consultas parten de unidades_visibles(usuario) (consorcio/permisos.py),
nunca de Expensa.objects.all(): una expensa de otra unidad no existe para estas
vistas (el detalle de una ajena da 404, no 403, así no se revela que existe).
"""
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views import View
from django.views.generic import DetailView, ListView, TemplateView

from consorcio.permisos import (
    SoloPortalMixin, SoloPropietarioMixin, inquilino_de, propietario_de,
)
from expensas import servicios
from inquilinos import servicios as servicios_inquilinos
from inquilinos.models import Inquilino
from unidades.models import Unidad


class MiCuentaView(SoloPortalMixin, TemplateView):
    template_name = 'portal/mi_cuenta.html'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        usuario = self.request.user
        propietario = propietario_de(usuario)
        inquilino = inquilino_de(usuario)

        unidades = list(self.unidades.select_related('titular'))
        for unidad in unidades:
            unidad.deuda = servicios.deuda_de_unidad(unidad)
        expensas = servicios.expensas_de_unidades(unidades)
        impagas = expensas.filter(pagada=False)
        contexto.update({
            'propietario': propietario,
            'inquilino': inquilino,
            'nombre': propietario.nombre if propietario else inquilino.nombre,
            'unidades': unidades,
            'deuda_total': servicios.sumar_montos(impagas),
            'cantidad_impagas': impagas.count(),
            'ultimas': expensas[:5],
        })
        if propietario is not None:
            mis_unidades = [u for u in unidades if u.titular_id == propietario.pk]
            contexto['estado_inquilinos'] = servicios_inquilinos.estado_inquilinos(mis_unidades)
        return contexto


class MisExpensasView(SoloPortalMixin, ListView):
    template_name = 'portal/mis_expensas.html'
    context_object_name = 'expensas'

    def get_queryset(self):
        expensas = servicios.expensas_de_unidades(self.unidades)
        return servicios.filtrar_por_estado(expensas, self.request.GET.get('estado'))

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['estado'] = self.request.GET.get('estado', '')
        return contexto


class MiExpensaView(SoloPortalMixin, DetailView):
    template_name = 'portal/mi_expensa.html'
    context_object_name = 'expensa'

    def get_queryset(self):
        # get_object() busca el pk DENTRO de este queryset: si es de otra unidad -> 404
        return servicios.expensas_de_unidades(self.unidades)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['deuda_unidad'] = servicios.deuda_de_unidad(self.object.unidad)
        return contexto


class GenerarInvitacionView(SoloPropietarioMixin, View):
    """POST: genera el código de invitación de una unidad propia."""
    http_method_names = ['post']

    def post(self, request, pk):
        # Solo entre SUS unidades: la de otro propietario da 404.
        unidad = get_object_or_404(Unidad, pk=pk, titular=self.propietario)
        try:
            invitacion = servicios_inquilinos.generar_invitacion(unidad, request.user)
        except ValidationError as error:
            messages.error(request, error.messages[0])
        else:
            vence = timezone.localtime(invitacion.vence).strftime('%d/%m/%Y %H:%M')
            messages.success(
                request,
                f'Código de invitación para {unidad}: {invitacion.codigo} (vence el {vence}). '
                'Compartilo con tu inquilino para que se registre.',
            )
        return redirect('portal:mi_cuenta')


class BajaInquilinoView(SoloPropietarioMixin, DetailView):
    """GET: confirmación. POST: da de baja al inquilino activo de una unidad propia."""
    template_name = 'portal/inquilino_confirmar_baja.html'
    context_object_name = 'inquilino'

    def get_queryset(self):
        return Inquilino.objects.filter(unidad__titular=self.propietario, activo=True)

    def post(self, request, *args, **kwargs):
        inquilino = self.get_object()
        try:
            servicios_inquilinos.dar_de_baja_inquilino(inquilino, request.user)
        except ValidationError as error:
            messages.error(request, error.messages[0])
        else:
            messages.success(request, f'{inquilino.nombre} fue dado/a de baja de la unidad {inquilino.unidad}.')
        return redirect('portal:mi_cuenta')
