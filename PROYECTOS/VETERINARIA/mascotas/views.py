from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Count, Q
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView

from .forms import EspecieForm, RazaForm
from .models import Especie, Raza


class EspecieListView(ListView):
    model = Especie
    template_name = 'mascotas/especie_list.html'
    context_object_name = 'especies'

    def get_queryset(self):
        queryset = super().get_queryset().annotate(cantidad_razas=Count('razas'))
        q = self.request.GET.get('q', '').strip()
        if q:
            queryset = queryset.filter(nombre__icontains=q)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['q'] = self.request.GET.get('q', '').strip()
        return context


class EspecieCreateView(SuccessMessageMixin, CreateView):
    model = Especie
    form_class = EspecieForm
    template_name = 'mascotas/especie_form.html'
    success_url = reverse_lazy('mascotas:especie_lista')
    success_message = 'La especie fue creada correctamente.'


class EspecieUpdateView(SuccessMessageMixin, UpdateView):
    model = Especie
    form_class = EspecieForm
    template_name = 'mascotas/especie_form.html'
    success_url = reverse_lazy('mascotas:especie_lista')
    success_message = 'La especie fue actualizada correctamente.'


class RazaListView(ListView):
    model = Raza
    template_name = 'mascotas/raza_list.html'
    context_object_name = 'razas'

    def get_queryset(self):
        # Trae la especie en la misma consulta para evitar consultas extra.
        queryset = super().get_queryset().select_related('especie')
        q = self.request.GET.get('q', '').strip()
        especie_id = self.request.GET.get('especie', '').strip()
        if q:
            queryset = queryset.filter(
                Q(nombre__icontains=q) | Q(especie__nombre__icontains=q)
            )
        if especie_id.isdigit():
            queryset = queryset.filter(especie_id=int(especie_id))
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['q'] = self.request.GET.get('q', '').strip()
        context['especie_id'] = self.request.GET.get('especie', '').strip()
        context['especies'] = Especie.objects.all()
        return context


class RazaCreateView(SuccessMessageMixin, CreateView):
    model = Raza
    form_class = RazaForm
    template_name = 'mascotas/raza_form.html'
    success_url = reverse_lazy('mascotas:raza_lista')
    success_message = 'La raza fue creada correctamente.'


class RazaUpdateView(SuccessMessageMixin, UpdateView):
    model = Raza
    form_class = RazaForm
    template_name = 'mascotas/raza_form.html'
    success_url = reverse_lazy('mascotas:raza_lista')
    success_message = 'raza actualizada'