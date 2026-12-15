"""Vistas de consultas. Las reglas están en servicios.py, no acá."""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views import View
from django.views.generic import DetailView, ListView

from datetime import timedelta
from turnos.models import Turno
from .models import Consulta, VacunaAplicada

from . import servicios
from .forms import ConsultaForm, TratamientoFormSet, VacunaFormSet
from .models import Consulta

# Por ahora alcanza con estar logueado. Cuando el grupo tenga el permiso de
# "solo personal", se reemplaza LoginRequiredMixin por ese permiso.


class PorAtenderView(LoginRequiredMixin, ListView):
    """Turnos pendientes del día, de todos los veterinarios.

    Los ven el administrador y los veterinarios. Atender solo se puede cuando
    ya llegó la hora del turno (la vista de registrar lo controla); los que
    todavía no llegaron se muestran igual, para ver cómo viene el día.
    """
    template_name = 'consultas/por_atender.html'
    context_object_name = 'turnos'

    def _puede_ver_todos(self):
        usuario = self.request.user
        return usuario.is_superuser or hasattr(usuario, 'veterinario')

    def get_queryset(self):
        if not self._puede_ver_todos():
            return Turno.objects.none()
        return (
            Turno.objects.filter(
                estado=Turno.Estado.PENDIENTE,
                fecha_hora__date=timezone.localdate(),
                mascota__activa=True,
            )
            .select_related('mascota', 'veterinario')
            .order_by('fecha_hora')
        )

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['ahora'] = timezone.now()
        return contexto


class ConsultaListView(LoginRequiredMixin, ListView):
    """Listado de consultas, con búsqueda por nombre de mascota."""
    model = Consulta
    template_name = 'consultas/lista.html'
    context_object_name = 'consultas'
    paginate_by = 20

    def get_queryset(self):
        consultas = Consulta.objects.select_related('turno__mascota', 'turno__veterinario')
        texto = self.request.GET.get('q', '').strip()
        if texto:
            consultas = consultas.filter(turno__mascota__nombre__icontains=texto)
        return consultas

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['q'] = self.request.GET.get('q', '').strip()
        return contexto


class ConsultaDetailView(LoginRequiredMixin, DetailView):
    model = Consulta
    template_name = 'consultas/detalle.html'
    context_object_name = 'consulta'

    def get_queryset(self):
        return Consulta.objects.select_related(
            'turno__mascota', 'turno__veterinario',
        ).prefetch_related('vacunas_aplicadas__vacuna', 'tratamientos__medicamento')


class RegistrarConsultaView(LoginRequiredMixin, View):
    """Registra la consulta de un turno: formulario + vacunas + tratamientos."""
    template_name = 'consultas/registrar.html'

    def _turno(self, pk):
        return get_object_or_404(
            Turno.objects.select_related('mascota', 'veterinario'), pk=pk
        )

    def _no_se_puede_atender(self, request, turno):
        """Devuelve una redirección si el turno no se puede atender, o None si sí."""
        if hasattr(turno, 'consulta'):
            messages.info(request, 'Este turno ya tiene su consulta.')
            return redirect('consultas:detalle', pk=turno.consulta.pk)
        if turno.estado != Turno.Estado.PENDIENTE:
            messages.error(request, 'Solo se puede atender un turno pendiente.')
            return redirect('turnos:detalle', pk=turno.pk)
        if turno.fecha_hora > timezone.now():
            messages.error(request, 'Todavía no llegó la hora del turno.')
            return redirect('turnos:detalle', pk=turno.pk)
        if not turno.mascota.activa:
            messages.error(request, 'La mascota está inactiva: no puede recibir consultas.')
            return redirect('turnos:detalle', pk=turno.pk)
        return None

    def _mostrar(self, request, turno, formulario, vacunas, tratamientos):
        return render(request, self.template_name, {
            'turno': turno, 'formulario': formulario,
            'vacunas': vacunas, 'tratamientos': tratamientos,
        })

    def get(self, request, turno_pk):
        turno = self._turno(turno_pk)
        redireccion = self._no_se_puede_atender(request, turno)
        if redireccion:
            return redireccion
        return self._mostrar(
            request, turno, ConsultaForm(),
            VacunaFormSet(prefix='vacunas'), TratamientoFormSet(prefix='tratamientos'),
        )

    def post(self, request, turno_pk):
        turno = self._turno(turno_pk)
        redireccion = self._no_se_puede_atender(request, turno)
        if redireccion:
            return redireccion

        formulario = ConsultaForm(request.POST)
        vacunas = VacunaFormSet(request.POST, prefix='vacunas')
        tratamientos = TratamientoFormSet(request.POST, prefix='tratamientos')

        if formulario.is_valid() and vacunas.is_valid() and tratamientos.is_valid():
            # Solo las filas que se completaron (las vacías no cuentan).
            lista_vacunas = [
                {'vacuna': f.cleaned_data['vacuna'],
                 'fecha_refuerzo': f.cleaned_data.get('fecha_refuerzo')}
                for f in vacunas if f.has_changed()
            ]
            lista_tratamientos = [
                {'medicamento': f.cleaned_data['medicamento'],
                 'dosis': f.cleaned_data['dosis'],
                 'duracion_dias': f.cleaned_data['duracion_dias']}
                for f in tratamientos if f.has_changed()
            ]
            try:
                consulta = servicios.registrar_consulta(
                    turno=turno,
                    importe=formulario.cleaned_data['importe'],
                    diagnostico=formulario.cleaned_data['diagnostico'],
                    vacunas=lista_vacunas,
                    tratamientos=lista_tratamientos,
                )
            except ValidationError as error:
                messages.error(request, ' '.join(error.messages))
            else:
                messages.success(request, 'La consulta fue registrada.')
                return redirect('consultas:detalle', pk=consulta.pk)

        return self._mostrar(request, turno, formulario, vacunas, tratamientos)

class VacunasPorVencerView(LoginRequiredMixin, ListView):
    """Lista los refuerzos de vacunas que caen en los próximos 30 días."""
    template_name = 'consultas/vacunas_por_vencer.html'
    context_object_name = 'vacunas'

    def get_queryset(self):
        hoy = timezone.localdate()
        limite = hoy + timedelta(days=30)
        return (
            VacunaAplicada.objects.filter(
                fecha_refuerzo__gte=hoy,
                fecha_refuerzo__lte=limite,
                consulta__turno__mascota__activa=True,
            )
            .select_related('vacuna', 'consulta__turno__mascota')
            .prefetch_related('consulta__turno__mascota__duenios')
            .order_by('fecha_refuerzo')
        )
