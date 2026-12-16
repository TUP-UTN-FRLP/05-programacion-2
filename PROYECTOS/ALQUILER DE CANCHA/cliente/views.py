from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import ProtectedError
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from cuentas.permisos import AdminRequiredMixin

from .forms import ClienteForm
from .models import Cliente


class ClienteList(AdminRequiredMixin, ListView):
    model = Cliente
    template_name = 'cliente/lista.html'
    context_object_name = 'clientes'

    def get_queryset(self):
        return Cliente.objects.select_related(
            'ciudad__provincia__pais', 'ciudad_actual__provincia__pais')


class ClienteDetail(AdminRequiredMixin, DetailView):
    model = Cliente
    template_name = 'cliente/detalle.html'
    context_object_name = 'cliente'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        reservas = getattr(self.object, 'reservas', None)
        ctx['reservas'] = reservas.all() if reservas is not None else None
        return ctx


class ClienteCreate(AdminRequiredMixin, CreateView):
    model = Cliente
    form_class = ClienteForm
    template_name = 'cliente/form.html'
    success_url = reverse_lazy('cliente:lista')

    def form_valid(self, form):
        messages.success(self.request, 'Cliente creado correctamente.')
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, 'Revisá los datos ingresados.')
        return super().form_invalid(form)


class ClienteUpdate(AdminRequiredMixin, UpdateView):
    model = Cliente
    form_class = ClienteForm
    template_name = 'cliente/form.html'
    success_url = reverse_lazy('cliente:lista')

    def form_valid(self, form):
        messages.success(self.request, 'Cliente actualizado correctamente.')
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, 'Revisá los datos ingresados.')
        return super().form_invalid(form)


class ClienteDelete(AdminRequiredMixin, DeleteView):
    model = Cliente
    template_name = 'cliente/confirmar_eliminar.html'
    context_object_name = 'cliente'
    success_url = reverse_lazy('cliente:lista')

    def form_valid(self, form):
        try:
            respuesta = super().form_valid(form)
        except ProtectedError:
            messages.error(self.request, 'No se puede eliminar: el cliente tiene reservas registradas.')
            return redirect('cliente:detalle', pk=self.object.pk)
        messages.success(self.request, 'Cliente eliminado correctamente.')
        return respuesta


class MiPerfilView(LoginRequiredMixin, UpdateView):
    """Autoservicio: un usuario logueado ve y edita únicamente su propio Cliente."""

    model = Cliente
    form_class = ClienteForm
    template_name = 'cliente/mi_perfil.html'
    success_url = reverse_lazy('cliente:mi_perfil')

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and getattr(request.user, 'cliente', None) is None:
            messages.error(request, 'Tu cuenta todavía no tiene un perfil de cliente asociado.')
            return redirect('inicio')
        return super().dispatch(request, *args, **kwargs)

    def get_object(self, queryset=None):
        return self.request.user.cliente

    def form_valid(self, form):
        messages.success(self.request, 'Tus datos se actualizaron correctamente.')
        return super().form_valid(form)
