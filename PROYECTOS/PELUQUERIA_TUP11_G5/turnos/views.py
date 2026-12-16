import re

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView

from clientes.models import Cliente
from servicios.models import Estilista, Servicio

from . import servicios as reglas
from .forms import TurnoForm
from .models import Turno


class InicioView(TemplateView):
    """Portada: resumen del día para el personal y catálogo para el público."""

    template_name = 'inicio.html'

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['servicios'] = Servicio.objects.filter(activo=True)[:6]
        if self.request.user.is_authenticated:
            hoy = reglas.turnos_del_dia()
            contexto['turnos_hoy'] = hoy
            contexto['resumen'] = {
                'clientes': Cliente.objects.count(),
                'estilistas': Estilista.objects.filter(activo=True).count(),
                'turnos_hoy': hoy.filter(estado__in=Turno.ESTADOS_ACTIVOS).count(),
                'pendientes': Turno.objects.filter(
                    estado=Turno.Estado.PENDIENTE, fecha_hora__gte=timezone.now()
                ).count(),
            }
        return contexto


class TurnoListView(LoginRequiredMixin, ListView):
    model = Turno
    paginate_by = 15

    def get_queryset(self):
        turnos = Turno.objects.select_related('cliente', 'estilista', 'servicio')
        filtros = self.request.GET
        # Los filtros llegan por la URL: los valores inválidos se ignoran
        # (por ejemplo ?fecha=abc o ?estilista=xyz) en lugar de dar error 500.
        if filtros.get('estado') in Turno.Estado.values:
            turnos = turnos.filter(estado=filtros['estado'])
        # Solo números comunes de hasta 9 cifras (isdigit() aceptaría "²" y daría error).
        if re.fullmatch(r'[0-9]{1,9}', filtros.get('estilista', '')):
            turnos = turnos.filter(estilista_id=int(filtros['estilista']))
        fecha = self._leer_fecha(filtros.get('fecha'))
        if fecha:
            turnos = turnos.filter(fecha_hora__date=fecha)
        if filtros.get('cuando') == 'proximos':
            turnos = turnos.filter(fecha_hora__gte=timezone.now())
        elif filtros.get('cuando') == 'pasados':
            turnos = turnos.filter(fecha_hora__lt=timezone.now()).order_by('-fecha_hora')
        return turnos

    @staticmethod
    def _leer_fecha(texto):
        """Convierte 'AAAA-MM-DD' en fecha; devuelve None si no es válida."""
        try:
            return parse_date(texto or '')
        except ValueError:  # formato correcto pero fecha imposible, ej. 2026-13-45
            return None

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['estados'] = Turno.Estado.choices
        contexto['estilistas'] = Estilista.objects.all()
        contexto['filtros'] = self.request.GET
        # Conserva los filtros al cambiar de página.
        parametros = self.request.GET.copy()
        parametros.pop('page', None)
        contexto['parametros'] = parametros.urlencode()
        return contexto


class TurnoDetailView(LoginRequiredMixin, DetailView):
    model = Turno

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['transiciones'] = [
            (estado, Turno.Estado(estado).label) for estado in reglas.TRANSICIONES[self.object.estado]
        ]
        return contexto


class TurnoGuardarMixin:
    """Create y Update comparten el guardado a través de la capa de servicios."""

    model = Turno
    form_class = TurnoForm
    mensaje_exito = ''

    def form_valid(self, form):
        try:
            self.object = reglas.guardar_turno(form.instance)
        except ValidationError as error:
            form.add_error(None, error)
            return self.form_invalid(form)
        messages.success(self.request, f'{self.mensaje_exito}: {self.object}.')
        return redirect('turnos:detalle', pk=self.object.pk)


class TurnoCreateView(LoginRequiredMixin, TurnoGuardarMixin, CreateView):
    mensaje_exito = 'Turno registrado'

    def get_initial(self):
        # Permite llegar con el cliente ya elegido: /turnos/nuevo/?cliente=3
        return {'cliente': self.request.GET.get('cliente')}


class TurnoUpdateView(LoginRequiredMixin, TurnoGuardarMixin, UpdateView):
    mensaje_exito = 'Turno actualizado'

    def dispatch(self, request, *args, **kwargs):
        turno = get_object_or_404(Turno, pk=kwargs['pk'])
        if request.user.is_authenticated and not turno.es_activo:
            messages.error(request, 'Solo se pueden modificar turnos pendientes o confirmados.')
            return redirect('turnos:detalle', pk=turno.pk)
        return super().dispatch(request, *args, **kwargs)


class TurnoDeleteView(LoginRequiredMixin, DeleteView):
    model = Turno
    success_url = reverse_lazy('turnos:lista')

    def form_valid(self, form):
        messages.success(self.request, f'Turno eliminado: {self.object}.')
        return super().form_valid(form)


class CambiarEstadoView(LoginRequiredMixin, View):
    """Confirma, completa o cancela un turno (solo por POST)."""

    def post(self, request, pk, estado):
        turno = get_object_or_404(Turno, pk=pk)
        try:
            reglas.cambiar_estado(turno, estado)
        except (ValidationError, ValueError, KeyError) as error:
            texto = error.messages[0] if isinstance(error, ValidationError) else 'Estado inválido.'
            messages.error(request, texto)
        else:
            messages.success(request, f'Turno {turno.get_estado_display().lower()}.')
        siguiente = request.POST.get('siguiente', '')
        if not url_has_allowed_host_and_scheme(siguiente, allowed_hosts={request.get_host()}):
            siguiente = reverse('turnos:detalle', args=[turno.pk])
        return redirect(siguiente)
