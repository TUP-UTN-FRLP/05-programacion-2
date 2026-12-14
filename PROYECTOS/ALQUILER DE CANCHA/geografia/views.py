from django.contrib import messages
from django.db.models import ProtectedError
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from cuentas.permisos import AdminRequiredMixin

from .models import Ciudad, Pais, Provincia, Sede


class EliminarProtegidoMixin:
    """Al eliminar, avisa con un mensaje si el registro tiene datos asociados (on_delete=PROTECT)."""

    nombre_detalle = ""  # nombre de la URL de detalle, p. ej. "pais_detalle"

    def form_valid(self, form):
        try:
            response = super().form_valid(form)
        except ProtectedError:
            messages.error(self.request, "No se puede eliminar porque tiene datos asociados.")
            return redirect(f"geografia:{self.nombre_detalle}", pk=self.object.pk)
        messages.success(self.request, "Eliminado correctamente.")
        return response


class MensajeGuardadoMixin:
    def form_valid(self, form):
        messages.success(self.request, "Guardado correctamente.")
        return super().form_valid(form)


# ----------------------------------------------------------------- País
class PaisList(AdminRequiredMixin, ListView):
    model = Pais
    template_name = "geografia/pais_lista.html"


class PaisDetail(AdminRequiredMixin, DetailView):
    model = Pais
    template_name = "geografia/pais_detalle.html"


class PaisCreate(AdminRequiredMixin, MensajeGuardadoMixin, CreateView):
    model = Pais
    fields = ["nombre"]
    template_name = "geografia/pais_form.html"
    success_url = reverse_lazy("geografia:pais_lista")


class PaisUpdate(AdminRequiredMixin, MensajeGuardadoMixin, UpdateView):
    model = Pais
    fields = ["nombre"]
    template_name = "geografia/pais_form.html"
    success_url = reverse_lazy("geografia:pais_lista")


class PaisDelete(AdminRequiredMixin, EliminarProtegidoMixin, DeleteView):
    model = Pais
    template_name = "geografia/pais_confirmar_eliminar.html"
    success_url = reverse_lazy("geografia:pais_lista")
    nombre_detalle = "pais_detalle"


# ----------------------------------------------------------------- Provincia
class ProvinciaList(AdminRequiredMixin, ListView):
    model = Provincia
    template_name = "geografia/provincia_lista.html"

    def get_queryset(self):
        return Provincia.objects.select_related("pais")


class ProvinciaDetail(AdminRequiredMixin, DetailView):
    model = Provincia
    template_name = "geografia/provincia_detalle.html"


class ProvinciaCreate(AdminRequiredMixin, MensajeGuardadoMixin, CreateView):
    model = Provincia
    fields = ["nombre", "pais"]
    template_name = "geografia/provincia_form.html"
    success_url = reverse_lazy("geografia:provincia_lista")


class ProvinciaUpdate(AdminRequiredMixin, MensajeGuardadoMixin, UpdateView):
    model = Provincia
    fields = ["nombre", "pais"]
    template_name = "geografia/provincia_form.html"
    success_url = reverse_lazy("geografia:provincia_lista")


class ProvinciaDelete(AdminRequiredMixin, EliminarProtegidoMixin, DeleteView):
    model = Provincia
    template_name = "geografia/provincia_confirmar_eliminar.html"
    success_url = reverse_lazy("geografia:provincia_lista")
    nombre_detalle = "provincia_detalle"


# ----------------------------------------------------------------- Ciudad
class CiudadList(AdminRequiredMixin, ListView):
    model = Ciudad
    template_name = "geografia/ciudad_lista.html"

    def get_queryset(self):
        return Ciudad.objects.select_related("provincia__pais")


class CiudadDetail(AdminRequiredMixin, DetailView):
    model = Ciudad
    template_name = "geografia/ciudad_detalle.html"


class CiudadCreate(AdminRequiredMixin, MensajeGuardadoMixin, CreateView):
    model = Ciudad
    fields = ["nombre", "cod_postal", "provincia"]
    template_name = "geografia/ciudad_form.html"
    success_url = reverse_lazy("geografia:ciudad_lista")


class CiudadUpdate(AdminRequiredMixin, MensajeGuardadoMixin, UpdateView):
    model = Ciudad
    fields = ["nombre", "cod_postal", "provincia"]
    template_name = "geografia/ciudad_form.html"
    success_url = reverse_lazy("geografia:ciudad_lista")


class CiudadDelete(AdminRequiredMixin, EliminarProtegidoMixin, DeleteView):
    model = Ciudad
    template_name = "geografia/ciudad_confirmar_eliminar.html"
    success_url = reverse_lazy("geografia:ciudad_lista")
    nombre_detalle = "ciudad_detalle"


# ----------------------------------------------------------------- Sede
class SedeList(AdminRequiredMixin, ListView):
    model = Sede
    template_name = "geografia/sede_lista.html"

    def get_queryset(self):
        return Sede.objects.select_related("ciudad__provincia__pais")


class SedeDetail(AdminRequiredMixin, DetailView):
    model = Sede
    template_name = "geografia/sede_detalle.html"


class SedeCreate(AdminRequiredMixin, MensajeGuardadoMixin, CreateView):
    model = Sede
    fields = ["nombre", "direccion", "ciudad"]
    template_name = "geografia/sede_form.html"
    success_url = reverse_lazy("geografia:sede_lista")


class SedeUpdate(AdminRequiredMixin, MensajeGuardadoMixin, UpdateView):
    model = Sede
    fields = ["nombre", "direccion", "ciudad"]
    template_name = "geografia/sede_form.html"
    success_url = reverse_lazy("geografia:sede_lista")


class SedeDelete(AdminRequiredMixin, EliminarProtegidoMixin, DeleteView):
    model = Sede
    template_name = "geografia/sede_confirmar_eliminar.html"
    success_url = reverse_lazy("geografia:sede_lista")
    nombre_detalle = "sede_detalle"

# ----------------------------------------------------------------- Views Públicas
class SedePublicaList(ListView):
    model = Sede
    template_name = "geografia/sede_publica_lista.html"
    context_object_name = "sedes"

    def get_queryset(self):
        queryset = Sede.objects.select_related("ciudad__provincia__pais").all()
        ciudad_id = self.request.GET.get("ciudad")
        if ciudad_id:
            queryset = queryset.filter(ciudad_id=ciudad_id)
            return queryset
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["ciudades"] = Ciudad.objects.select_related("provincia__pais").order_by("nombre")
        context["ciudad_seleccionada"] = self.request.GET.get("ciudad", "")
        return context
