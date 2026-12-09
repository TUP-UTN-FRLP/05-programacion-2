from django.contrib import messages
from django.db.models import ProtectedError
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import CanchaForm
from .models import Cancha


class CanchaList(ListView):
    model = Cancha
    template_name = "cancha/lista.html"

    def get_queryset(self):
        return Cancha.objects.select_related("sede__ciudad")


class CanchaDetail(DetailView):
    model = Cancha
    template_name = "cancha/detalle.html"

    def get_queryset(self):
        return Cancha.objects.select_related("sede__ciudad")


class CanchaCreate(CreateView):
    model = Cancha
    form_class = CanchaForm
    template_name = "cancha/form.html"
    success_url = reverse_lazy("cancha:lista")

    def form_valid(self, form):
        messages.success(self.request, "Cancha creada correctamente.")
        return super().form_valid(form)


class CanchaUpdate(UpdateView):
    model = Cancha
    form_class = CanchaForm
    template_name = "cancha/form.html"
    success_url = reverse_lazy("cancha:lista")

    def form_valid(self, form):
        messages.success(self.request, "Cancha actualizada correctamente.")
        return super().form_valid(form)


class CanchaDelete(DeleteView):
    model = Cancha
    template_name = "cancha/confirmar_eliminar.html"
    success_url = reverse_lazy("cancha:lista")

    def form_valid(self, form):
        try:
            response = super().form_valid(form)
        except ProtectedError:
            messages.error(self.request, "No se puede eliminar la cancha porque tiene datos asociados.")
            return redirect("cancha:detalle", pk=self.object.pk)
        messages.success(self.request, "Cancha eliminada correctamente.")
        return response
