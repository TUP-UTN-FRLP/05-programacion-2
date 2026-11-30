from django.urls import reverse_lazy
from django.views.generic import ListView, DetailView, CreateView, UpdateView
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Q
from .models import Duenio, PersonaFisica, PersonaJuridica
from .forms import PersonaFisicaForm, PersonaJuridicaForm


#listado con buscador
class DuenioListView(ListView):
    model = Duenio
    template_name = 'duienios/duenio_list.html'
    context_object_name = 'duenios'

    def get_queryset(self):
        queryset = super().get_queryset()
        q = self.request.GET.get('q', '').strip()
        if q:
            queryset = queryset.filter(
                Q(nombre__icontains=q) |
                Q(personafisica__apellido__icontains=q) |
                Q(personafisica__dni__icontains=q) |
                Q(personajuridica__cuit__icontains=q)
            ).distinct()
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['q'] = self.request.GET.get('q', '')
        return context


#Detalle de dueño
class DuenioDetailView(DetailView):
    model = Duenio
    template_name = 'duenios/duenios_detail.html'
    context_object_name = 'duenio'

#Persona fisica alta y edición
class PersonaFisicaCreateView(SuccessMessageMixin, CreateView):
    model = PersonaFisica
    form_class = PersonaFisicaForm
    template_name = 'duenios/duenio_form.html'
    success_url = reverse_lazy('duenios:lista')
    success_message = "La Persona Física fue registrada exitosamente."


class PersonaFisicaUpdateView(SuccessMessageMixin, UpdateView):
    model = PersonaFisica
    form_class = PersonaFisicaForm
    template_name = 'duenios/duenio_form.html'
    success_url = reverse_lazy('duenios:lista')
    success_message = "Los datos de la Persona Física fueron actualizados."


#Persona Jurídica: alta y edición
class PersonaJuridicaCreateView(SuccessMessageMixin, CreateView):
    model = PersonaJuridica
    form_class = PersonaJuridicaForm
    template_name = 'duenios/duenio_form.html'
    success_url = reverse_lazy('duenios:lista')
    success_message = "La Persona Jurídica fue registrada exitosamente."


class PersonaJuridicaUpdateView(SuccessMessageMixin, UpdateView):
    model = PersonaJuridica
    form_class = PersonaJuridicaForm
    template_name = 'duenios/duenio_form.html'
    success_url = reverse_lazy('duenios:lista')
    success_message = "Los datos de la Persona Jurídica fueron actualizados."     