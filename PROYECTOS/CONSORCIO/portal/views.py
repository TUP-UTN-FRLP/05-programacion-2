"""
Portal de propietarios e inquilinos.

Todas las consultas parten de unidades_visibles(usuario) (consorcio/permisos.py),
nunca de Expensa.objects.all(): una expensa de otra unidad no existe para estas
vistas (el detalle de una ajena da 404, no 403, así no se revela que existe).
"""
from django.contrib import messages
from django.contrib.auth.views import PasswordChangeView
from django.contrib.messages.views import SuccessMessageMixin
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import DetailView, ListView, TemplateView

from consorcio.permisos import (
    SoloPortalMixin, SoloPropietarioMixin, inquilino_de, propietario_de,
)
from expensas import servicios
from inquilinos import servicios as servicios_inquilinos
from expensas.models import CuponPago
from expensas.pdf import respuesta_pdf
from inquilinos.models import Inquilino
from unidades.models import Unidad

from .forms import CambioContrasenaForm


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
        expensas = servicios.con_cupon_vigente(servicios.expensas_de_unidades(self.unidades))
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
        cupones = self.object.cupones.select_related('pagado_por__propietario')
        contexto['cupon_pago'] = cupones.filter(estado=CuponPago.Estado.PAGADO).first()
        contexto['cupon_pendiente'] = next((c for c in cupones if c.vigente), None)
        contexto['detalle'] = servicios.detalle_de_expensa(self.object)
        contexto['grafico'] = servicios.grafico_de_expensa(self.object, contexto['detalle'])
        return contexto


class MiExpensaPdfView(SoloPortalMixin, View):
    """
    PDF de una expensa del portal. Igual que MiExpensaView, se busca SIEMPRE
    dentro de las unidades visibles del usuario: una ajena da 404.
    """
    http_method_names = ['get']

    def get(self, request, pk):
        expensa = get_object_or_404(servicios.expensas_de_unidades(self.unidades), pk=pk)
        return respuesta_pdf(expensa)


class CuponesDelPortalMixin(SoloPortalMixin):
    """Los cupones de las expensas de SUS unidades; cualquier otro da 404."""

    def cupones(self):
        return CuponPago.objects.filter(expensa__unidad__in=self.unidades).select_related('expensa__unidad')


class GenerarCuponView(SoloPortalMixin, View):
    """POST: genera (o reutiliza) el cupón de una expensa impaga y lo muestra."""
    http_method_names = ['post']

    def post(self, request, pk):
        expensa = get_object_or_404(servicios.expensas_de_unidades(self.unidades), pk=pk)
        try:
            cupon = servicios.generar_cupon(expensa, request.user)
        except ValidationError as error:
            messages.error(request, error.messages[0])
            return redirect('portal:mi_expensa', pk=expensa.pk)
        return redirect('portal:cupon', pk=cupon.pk)


class CuponView(CuponesDelPortalMixin, DetailView):
    template_name = 'portal/cupon.html'
    context_object_name = 'cupon'

    def get_queryset(self):
        return self.cupones()


class PagarCuponView(CuponesDelPortalMixin, View):
    """POST: pago SIMULADO del cupón (no hay pasarela real)."""
    http_method_names = ['post']

    def post(self, request, pk):
        cupon = get_object_or_404(self.cupones(), pk=pk)
        try:
            servicios.pagar_cupon(cupon, request.user)
        except ValidationError as error:
            messages.error(request, error.messages[0])
            return redirect('portal:cupon', pk=cupon.pk)
        messages.success(request, f'Pago registrado: la expensa {cupon.expensa} quedó pagada con el cupón {cupon.codigo}.')
        return redirect('portal:mi_expensa', pk=cupon.expensa_id)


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


class CambiarContrasenaView(SoloPortalMixin, SuccessMessageMixin, PasswordChangeView):
    """
    La vista de Django para cambiar la contraseña, solo para usuarios del portal
    (el staff la cambia desde el admin de Django). PasswordChangeView ya llama a
    update_session_auth_hash: la sesión actual sigue abierta y se cierran las demás.
    """
    form_class = CambioContrasenaForm
    template_name = 'portal/cambiar_contrasena.html'
    success_url = reverse_lazy('portal:mi_cuenta')
    success_message = 'Contraseña actualizada.'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        usuario = self.request.user
        roles = []
        if propietario_de(usuario) is not None:
            roles.append('Propietario')
        if inquilino_de(usuario) is not None:
            roles.append('Inquilino')
        contexto['rol'] = ' e '.join(roles).capitalize()      # "Propietario e inquilino" si es ambas
        contexto['unidades'] = self.unidades
        return contexto
