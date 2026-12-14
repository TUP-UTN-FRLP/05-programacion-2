from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, DetailView, UpdateView

from peluqueria.vistas import BorradoProtegidoView, BusquedaListView

from .forms import ClienteForm
from .models import Cliente

# Los datos de los clientes son personales: todas las vistas piden login.


class ClienteListView(LoginRequiredMixin, BusquedaListView):
    model = Cliente
    campos_busqueda = ['nombre', 'apellido', 'dni']


class ClienteDetailView(LoginRequiredMixin, DetailView):
    model = Cliente

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['turnos'] = self.object.turnos.select_related('estilista', 'servicio')
        return contexto


class ClienteCreateView(LoginRequiredMixin, SuccessMessageMixin, CreateView):
    model = Cliente
    form_class = ClienteForm
    success_message = 'Cliente "%(nombre)s %(apellido)s" creado.'

    def get_success_url(self):
        return reverse_lazy('clientes:detalle', kwargs={'pk': self.object.pk})


class ClienteUpdateView(LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Cliente
    form_class = ClienteForm
    success_message = 'Cliente "%(nombre)s %(apellido)s" actualizado.'

    def get_success_url(self):
        return reverse_lazy('clientes:detalle', kwargs={'pk': self.object.pk})


class ClienteDeleteView(BorradoProtegidoView):
    model = Cliente
    success_url = reverse_lazy('clientes:lista')
    url_detalle = 'clientes:detalle'
    mensaje_protegido = 'No se puede eliminar: el cliente tiene turnos registrados.'
