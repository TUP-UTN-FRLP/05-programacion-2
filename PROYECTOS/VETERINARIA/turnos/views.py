"""Vistas de turnos.

Cada vista recibe el pedido, usa un formulario o un servicio, y elige la
plantilla. Las reglas NO están acá: están en servicios.py.
"""
from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View
from django.views.generic import DetailView, FormView, ListView, TemplateView

from veterinarios.models import Veterinario

from . import servicios
from .forms import AgendaForm, FiltroTurnosForm, GuardiaForm, ReservaForm
from .models import Turno


def _mensaje_de_error(error):
    """Convierte un ValidationError en un texto para mostrar."""
    return ' '.join(error.messages)


class AgendaView(LoginRequiredMixin, TemplateView):
    """Muestra los horarios libres y los turnos de un veterinario en un día."""
    template_name = 'turnos/agenda.html'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        # El formulario es de tipo GET: la dirección queda compartible.
        formulario = AgendaForm(self.request.GET or None)
        contexto['formulario'] = formulario

        if formulario.is_valid():
            veterinario = formulario.cleaned_data['veterinario']
            fecha = formulario.cleaned_data['fecha']
            libres = servicios.horarios_libres(veterinario, fecha)
            contexto['veterinario'] = veterinario
            contexto['fecha'] = fecha
            contexto['libres'] = [
                {
                    'hora': timezone.localtime(inicio),
                    'iso': timezone.localtime(inicio).strftime('%Y-%m-%dT%H:%M'),
                }
                for inicio in libres
            ]
            contexto['turnos_del_dia'] = (
                servicios.turnos_visibles(self.request.user)
                .filter(veterinario=veterinario, fecha_hora__date=fecha)
                .select_related('mascota')
                .order_by('fecha_hora')
            )
        return contexto


class ReservarView(LoginRequiredMixin, FormView):
    """Reserva un turno: llama al servicio y muestra el resultado."""
    template_name = 'turnos/reservar.html'
    form_class = ReservaForm

    def get_form(self, form_class=None):
        formulario = super().get_form(form_class)
        if not self.request.user.is_staff:
            # Un dueño solo puede sacar turno para sus mascotas (también se valida el POST).
            mascotas = formulario.fields['mascota']
            mascotas.queryset = mascotas.queryset.filter(duenios__personafisica__user=self.request.user)
        return formulario

    def get_initial(self):
        # Vienen de la agenda, en la dirección: ?veterinario=1&fecha_hora=...
        return {
            'veterinario': self.request.GET.get('veterinario'),
            'fecha_hora': self.request.GET.get('fecha_hora'),
        }

    def get_context_data(self, **kwargs):
        """Pasa a la plantilla el veterinario y el horario elegidos, para mostrarlos."""
        contexto = super().get_context_data(**kwargs)
        formulario = contexto['form']
        origen = formulario.data if formulario.is_bound else formulario.initial
        try:
            contexto['veterinario'] = Veterinario.objects.filter(
                pk=origen.get('veterinario') or None).first()
        except (TypeError, ValueError):
            contexto['veterinario'] = None
        try:
            contexto['horario'] = datetime.strptime(
                origen.get('fecha_hora'), '%Y-%m-%dT%H:%M')
        except (TypeError, ValueError):
            contexto['horario'] = None
        return contexto

    def form_valid(self, formulario):
        datos = formulario.cleaned_data
        try:
            turno = servicios.reservar_turno(
                mascota=datos['mascota'],
                veterinario=datos['veterinario'],
                fecha_hora=datos['fecha_hora'],
                motivo=datos['motivo'],
                creado_por=self.request.user,
            )
        except ValidationError as error:
            messages.error(self.request, _mensaje_de_error(error))
            return self.form_invalid(formulario)
        messages.success(self.request, 'El turno fue reservado.')
        return redirect('turnos:detalle', pk=turno.pk)


class TurnoListView(LoginRequiredMixin, ListView):
    """Listado de turnos, con filtros opcionales."""
    model = Turno
    template_name = 'turnos/lista.html'
    context_object_name = 'turnos'
    paginate_by = 20

    def get_queryset(self):
        turnos = (
            servicios.turnos_visibles(self.request.user)
            .select_related('mascota', 'veterinario')
            .order_by('fecha_hora')
        )
        filtro = FiltroTurnosForm(self.request.GET)
        if filtro.is_valid():
            datos = filtro.cleaned_data
            if datos['estado'] == 'URGENCIA':
                turnos = turnos.filter(es_guardia=True)
            elif datos['estado']:
                turnos = turnos.filter(estado=datos['estado'])
            if datos['veterinario']:
                turnos = turnos.filter(veterinario=datos['veterinario'])
            if datos['fecha']:
                turnos = turnos.filter(fecha_hora__date=datos['fecha'])
        return turnos


    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['filtro'] = FiltroTurnosForm(self.request.GET)
        return contexto


class TurnoDetailView(LoginRequiredMixin, DetailView):
    model = Turno
    template_name = 'turnos/detalle.html'
    context_object_name = 'turno'

    def get_queryset(self):
        return servicios.turnos_visibles(self.request.user)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        turno = contexto['turno']
        # El botón "Registrar consulta" aparece cuando el turno ya se puede atender.
        contexto['listo_para_atender'] = (
            turno.estado == Turno.Estado.PENDIENTE
            and turno.fecha_hora <= timezone.now()
            and turno.mascota.activa
        )
        return contexto


class CancelarTurnoView(LoginRequiredMixin, View):
    """GET pide confirmación; POST cancela (siempre con POST: cambia datos)."""

    def _turno(self, pk):
        return get_object_or_404(
            servicios.turnos_visibles(self.request.user).select_related('mascota', 'veterinario'), pk=pk
        )

    def get(self, request, pk):
        return render(request, 'turnos/confirmar_cancelacion.html',
                      {'turno': self._turno(pk)})

    def post(self, request, pk):
        turno = self._turno(pk)
        try:
            servicios.cancelar_turno(turno, usuario=request.user)
        except ValidationError as error:
            messages.error(request, _mensaje_de_error(error))
        except PermissionDenied as error:
            messages.error(request, str(error))
        else:
            # error = cartel rojo. La cancelación salió bien, pero se destaca como baja.
            messages.error(request, 'El turno fue cancelado.')
        return redirect('turnos:detalle', pk=turno.pk)


class AgendaSemanaView(LoginRequiredMixin, UserPassesTestMixin, TemplateView):
    """Muestra los turnos agendados para los próximos 7 días (solo personal)."""
    template_name = 'turnos/semana.html'

    def test_func(self):
        return self.request.user.is_staff

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        hoy = timezone.localdate()
        dias = []
        for i in range(7):
            fecha = hoy + timedelta(days=i)
            turnos_dia = (
                Turno.objects.filter(fecha_hora__date=fecha)
                .select_related('mascota', 'veterinario')
                .order_by('fecha_hora')
            )
            dias.append({'fecha': fecha, 'turnos': turnos_dia})
        contexto['dias'] = dias
        return contexto
    
    
class GuardiaView(LoginRequiredMixin, UserPassesTestMixin, FormView):
    """Registra una guardia y lleva directo a cargar la consulta (solo personal)."""
    template_name = 'turnos/guardia.html'
    form_class = GuardiaForm

    def test_func(self):
        return self.request.user.is_staff

    def form_valid(self, formulario):
        datos = formulario.cleaned_data
        try:
            turno = servicios.crear_turno_guardia(
                mascota=datos['mascota'],
                veterinario=datos['veterinario'],
                motivo=datos['motivo'],
                creado_por=self.request.user,
            )
        except ValidationError as error:
            messages.error(self.request, _mensaje_de_error(error))
            return self.form_invalid(formulario)
        messages.success(self.request, 'La guardia fue registrada. Cargá la consulta.')
        return redirect('consultas:registrar', turno_pk=turno.pk)
