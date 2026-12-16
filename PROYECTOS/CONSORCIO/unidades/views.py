from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import ProtectedError
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from consorcio.permisos import SoloStaffMixin
from inquilinos import servicios as servicios_inquilinos

from .forms import UnidadForm
from .models import Unidad


class UnidadListView(SoloStaffMixin, ListView):
    model = Unidad

    def get_queryset(self):
        return servicios_inquilinos.con_inquilino_activo(Unidad.objects.select_related('titular'))


class UnidadDetailView(SoloStaffMixin, DetailView):
    model = Unidad

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['inquilino_activo'] = self.object.inquilino_activo
        contexto['inquilinos_anteriores'] = servicios_inquilinos.historial_de_unidad(self.object)
        return contexto


class UnidadCreateView(SoloStaffMixin, SuccessMessageMixin, CreateView):
    model = Unidad
    form_class = UnidadForm
    success_url = reverse_lazy('unidades:lista')
    success_message = 'Unidad creada.'


class UnidadUpdateView(SoloStaffMixin, SuccessMessageMixin, UpdateView):
    model = Unidad
    form_class = UnidadForm
    success_url = reverse_lazy('unidades:lista')
    success_message = 'Unidad actualizada.'


class UnidadDeleteView(SoloStaffMixin, DeleteView):
    model = Unidad
    success_url = reverse_lazy('unidades:lista')

    def form_valid(self, form):
        try:
            respuesta = super().form_valid(form)
        except ProtectedError:
            messages.error(
                self.request,
                'No se puede eliminar: la unidad tiene expensas o inquilinos registrados.',
            )
            return redirect('unidades:detalle', pk=self.object.pk)
        messages.success(self.request, 'Unidad eliminada.')
        return respuesta