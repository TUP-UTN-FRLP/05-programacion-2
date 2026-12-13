from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import ProtectedError
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from consorcio.permisos import SoloStaffMixin

from .forms import PropietarioForm
from .models import Propietario


class PropietarioListView(SoloStaffMixin, ListView):
    model = Propietario


class PropietarioDetailView(SoloStaffMixin, DetailView):
    model = Propietario


class PropietarioCreateView(SoloStaffMixin, SuccessMessageMixin, CreateView):
    model = Propietario
    form_class = PropietarioForm
    success_url = reverse_lazy('propietarios:lista')
    success_message = 'Propietario "%(nombre)s" creado.'


class PropietarioUpdateView(SoloStaffMixin, SuccessMessageMixin, UpdateView):
    model = Propietario
    form_class = PropietarioForm
    success_url = reverse_lazy('propietarios:lista')
    success_message = 'Propietario "%(nombre)s" actualizado.'


class PropietarioDeleteView(SoloStaffMixin, DeleteView):
    model = Propietario
    success_url = reverse_lazy('propietarios:lista')

    def form_valid(self, form):
        try:
            respuesta = super().form_valid(form)
        except ProtectedError:
            messages.error(
                self.request,
                'No se puede eliminar: el propietario tiene unidades a su nombre.',
            )
            return redirect('propietarios:detalle', pk=self.object.pk)
        messages.success(self.request, 'Propietario eliminado.')
        return respuesta