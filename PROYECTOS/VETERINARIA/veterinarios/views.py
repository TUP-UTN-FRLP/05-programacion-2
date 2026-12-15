from django.contrib.auth.mixins import UserPassesTestMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Q
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView

from .forms import VeterinarioForm
from .models import Veterinario

# Que sean solo para el personal lo controla accesos.middleware.SoloPersonalMiddleware.


class VeterinarioListView(ListView):
    """Listado con búsqueda por apellido o matrícula."""
    model = Veterinario
    context_object_name = 'veterinarios'
    template_name = 'veterinarios/lista.html'

    def get_queryset(self):
        veterinarios = super().get_queryset()
        texto = self.request.GET.get('q', '').strip()
        if texto:
            veterinarios = veterinarios.filter(
                Q(apellido__icontains=texto) | Q(matricula__icontains=texto)
            )
        return veterinarios

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['q'] = self.request.GET.get('q', '').strip()
        return context


class VeterinarioEdicionMixin(UserPassesTestMixin, SuccessMessageMixin):
    """Crear y editar veterinarios es solo para el administrador (superusuario)."""
    model = Veterinario
    form_class = VeterinarioForm
    template_name = 'veterinarios/form.html'
    success_url = reverse_lazy('veterinarios:lista')
    success_message = 'El veterinario se guardó.'

    def test_func(self):
        return self.request.user.is_superuser


class VeterinarioCreateView(VeterinarioEdicionMixin, CreateView):
    pass


class VeterinarioUpdateView(VeterinarioEdicionMixin, UpdateView):
    pass
