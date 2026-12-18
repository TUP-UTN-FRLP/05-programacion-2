"""Vistas genéricas reutilizadas por las tres apps.

Evitan repetir el mismo código de borrado y de búsqueda en cada app.
"""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import ProtectedError, Q
from django.shortcuts import redirect
from django.views.generic import DeleteView, ListView


class BusquedaListView(ListView):
    """ListView con un buscador simple por ?q= sobre `campos_busqueda`."""

    campos_busqueda = []
    paginate_by = 10

    def get_queryset(self):
        consulta = super().get_queryset()
        texto = self.request.GET.get('q', '').strip()
        if texto and self.campos_busqueda:
            filtro = Q()
            for campo in self.campos_busqueda:
                filtro |= Q(**{f'{campo}__icontains': texto})
            consulta = consulta.filter(filtro)
        return consulta

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['q'] = self.request.GET.get('q', '')
        return contexto


class BorradoProtegidoView(LoginRequiredMixin, DeleteView):
    """Borra el objeto o avisa si tiene turnos asociados (on_delete=PROTECT)."""

    mensaje_protegido = 'No se puede eliminar porque tiene turnos asociados.'
    url_detalle = None  # nombre de la URL de detalle, ej: 'clientes:detalle'

    def form_valid(self, form):
        nombre = str(self.object)
        try:
            respuesta = super().form_valid(form)
        except ProtectedError:
            messages.error(self.request, self.mensaje_protegido)
            return redirect(self.url_detalle, pk=self.object.pk)
        messages.success(self.request, f'"{nombre}" eliminado correctamente.')
        return respuesta
