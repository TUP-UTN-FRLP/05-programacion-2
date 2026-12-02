from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import ProtectedError
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import PropietarioForm
from .models import Propietario


class PropietarioListView(ListView):
    model = Propietario


class PropietarioDetailView(DetailView):
    model = Propietario


class PropietarioCreateView(SuccessMessageMixin, CreateView):
    model = Propietario
    form_class = PropietarioForm
    success_url = reverse_lazy('propietarios:lista')
    success_message = 'Propietario "%(nombre)s" creado.'


class PropietarioUpdateView(SuccessMessageMixin, UpdateView):
    model = Propietario
    form_class = PropietarioForm
    success_url = reverse_lazy('propietarios:lista')
    success_message = 'Propietario "%(nombre)s" actualizado.'


class PropietarioDeleteView(DeleteView):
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