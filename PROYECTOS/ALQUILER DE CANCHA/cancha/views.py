from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import ProtectedError
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from .forms import CanchaForm
from .models import Cancha


class SoloAdminMixin(UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_staff or self.request.user.is_superuser


class CanchaList(LoginRequiredMixin, ListView):
    model = Cancha
    template_name = "cancha/lista.html"

    def get_queryset(self):
        return Cancha.objects.select_related("sede__ciudad")


class CanchaDetail(LoginRequiredMixin, DetailView):
    model = Cancha
    template_name = "cancha/detalle.html"

    def get_queryset(self):
        return Cancha.objects.select_related("sede__ciudad")


class CanchaCreate(LoginRequiredMixin, SoloAdminMixin, CreateView):
    model = Cancha
    form_class = CanchaForm
    template_name = "cancha/form.html"
    success_url = reverse_lazy("cancha:lista")

    def form_valid(self, form):
        messages.success(self.request, "Cancha creada correctamente.")
        return super().form_valid(form)


class CanchaUpdate(LoginRequiredMixin, SoloAdminMixin, UpdateView):
    model = Cancha
    form_class = CanchaForm
    template_name = "cancha/form.html"
    success_url = reverse_lazy("cancha:lista")

    def form_valid(self, form):
        messages.success(self.request, "Cancha actualizada correctamente.")
        return super().form_valid(form)


class CanchaDelete(LoginRequiredMixin, SoloAdminMixin, DeleteView):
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
