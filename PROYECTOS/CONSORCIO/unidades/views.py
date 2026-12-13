from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import ProtectedError
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from consorcio.permisos import SoloStaffMixin

from .forms import UnidadForm
from .models import Unidad


class UnidadListView(SoloStaffMixin, ListView):
    model = Unidad
    queryset = Unidad.objects.select_related('titular')


class UnidadDetailView(SoloStaffMixin, DetailView):
    model = Unidad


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
                'No se puede eliminar: la unidad tiene expensas registradas.',
            )
            return redirect('unidades:detalle', pk=self.object.pk)
        messages.success(self.request, 'Unidad eliminada.')
        return respuesta