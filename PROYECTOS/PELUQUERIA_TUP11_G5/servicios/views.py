from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, DetailView, UpdateView

from peluqueria.vistas import BorradoProtegidoView, BusquedaListView

from .forms import EstilistaForm, ServicioForm
from .models import Estilista, Servicio

# El catálogo (listados y detalles) es público; altas, cambios y bajas piden login.


# ---------- Servicios ----------

class ServicioListView(BusquedaListView):
    model = Servicio
    campos_busqueda = ['nombre', 'descripcion']


class ServicioDetailView(DetailView):
    model = Servicio


class ServicioCreateView(LoginRequiredMixin, SuccessMessageMixin, CreateView):
    model = Servicio
    form_class = ServicioForm
    success_url = reverse_lazy('servicios:lista')
    success_message = 'Servicio "%(nombre)s" creado.'


class ServicioUpdateView(LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Servicio
    form_class = ServicioForm
    success_url = reverse_lazy('servicios:lista')
    success_message = 'Servicio "%(nombre)s" actualizado.'


class ServicioDeleteView(BorradoProtegidoView):
    model = Servicio
    success_url = reverse_lazy('servicios:lista')
    url_detalle = 'servicios:detalle'
    mensaje_protegido = 'No se puede eliminar: el servicio tiene turnos. Podés marcarlo como inactivo.'


# ---------- Estilistas ----------

class EstilistaListView(BusquedaListView):
    model = Estilista
    campos_busqueda = ['nombre', 'apellido']

    def get_queryset(self):
        return super().get_queryset().prefetch_related('servicios')


class EstilistaDetailView(DetailView):
    model = Estilista


class EstilistaCreateView(LoginRequiredMixin, SuccessMessageMixin, CreateView):
    model = Estilista
    form_class = EstilistaForm
    success_url = reverse_lazy('servicios:estilistas')
    success_message = 'Estilista "%(nombre)s %(apellido)s" creado.'


class EstilistaUpdateView(LoginRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Estilista
    form_class = EstilistaForm
    success_url = reverse_lazy('servicios:estilistas')
    success_message = 'Estilista "%(nombre)s %(apellido)s" actualizado.'


class EstilistaDeleteView(BorradoProtegidoView):
    model = Estilista
    success_url = reverse_lazy('servicios:estilistas')
    url_detalle = 'servicios:estilista_detalle'
    mensaje_protegido = 'No se puede eliminar: el estilista tiene turnos. Podés marcarlo como inactivo.'
