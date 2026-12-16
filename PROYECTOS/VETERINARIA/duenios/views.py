from django.core.exceptions import ValidationError
from django.db import transaction
from django.urls import reverse, reverse_lazy
from django.views.generic import ListView, DetailView, CreateView, UpdateView, FormView
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Q
from mascotas.models import MascotaDuenio, Raza
from .models import Duenio, PersonaFisica, PersonaJuridica
from .forms import MascotaDelDuenioForm, PersonaFisicaForm, PersonaJuridicaForm, SuspensionForm
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views import View
from django.db.models.functions import Coalesce, Lower
from accesos.servicios import crear_acceso


#listado con buscador
class DuenioListView(ListView):
    model = Duenio
    template_name = 'duenios/duenio_list.html'
    context_object_name = 'duenios'

    def get_queryset(self):
        queryset = super().get_queryset()
        q = self.request.GET.get('q', '').strip()
        if q:
            queryset = queryset.filter(
                Q(nombre__icontains=q) |
                Q(cuit_cuil__icontains=q) |
                Q(personafisica__apellido__icontains=q) |
                Q(personafisica__dni__icontains=q)
            ).distinct()

        estado = self.request.GET.get('estado', '')
        if estado == 'activos':
            queryset = queryset.filter(activo=True)
        elif estado == 'suspendidos':
            queryset = queryset.filter(activo=False)
        # Orden de la A a la Z: apellido (personas físicas) o razón social (jurídicas),
        # y después el nombre.
        queryset = queryset.annotate(
            clave_orden=Lower(Coalesce('personafisica__apellido', 'nombre'))
        ).order_by('clave_orden', 'nombre')
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['q'] = self.request.GET.get('q', '')
        context['estado'] = self.request.GET.get('estado', '')
        return context


#Detalle de dueño
class DuenioDetailView(DetailView):
    model = Duenio
    template_name = 'duenios/duenios_detail.html'
    context_object_name = 'duenio'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Las mascotas del dueño, con si es el responsable principal (MascotaDuenio).
        context['mascota_duenios'] = (
            self.object.mascota_duenios
            .select_related('mascota__raza__especie')
            .order_by('mascota__nombre')
        )
        return context


#Alta de una mascota desde la ficha del dueño
class MascotaDelDuenioCreateView(SuccessMessageMixin, CreateView):
    form_class = MascotaDelDuenioForm
    template_name = 'duenios/mascota_form.html'
    success_message = 'La mascota fue agregada al dueño.'

    def dispatch(self, request, *args, **kwargs):
        self.duenio = get_object_or_404(Duenio, pk=kwargs['pk'])
        # Un dueño suspendido (baja, fallecimiento, duplicado) no recibe mascotas nuevas.
        if not self.duenio.activo:
            messages.warning(request, 'El dueño está suspendido: reactivalo para agregarle mascotas.')
            return redirect('duenios:detalle', pk=self.duenio.pk)
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['duenio'] = self.duenio
        return kwargs
    
    @transaction.atomic
    def form_valid(self, form):
        respuesta = super().form_valid(form)
        # Una mascota nueva tiene un solo dueño: queda como responsable principal.
        MascotaDuenio.objects.create(mascota=self.object, duenio=self.duenio, es_principal=True)
        return respuesta

    def get_success_url(self):
        return reverse('duenios:detalle', args=[self.duenio.pk])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['duenio'] = self.duenio
        context['hay_razas'] = Raza.objects.exists()
        return context

#Persona fisica alta y edición
class PersonaFisicaCreateView(SuccessMessageMixin, CreateView):
    model = PersonaFisica
    form_class = PersonaFisicaForm
    template_name = 'duenios/duenio_form.html'
    success_url = reverse_lazy('duenios:lista')
    success_message = "La Persona Física fue registrada exitosamente."

    def form_valid(self, form):
        response = super().form_valid(form)
        try:
            user, clave = crear_acceso(self.object)
        except ValidationError as error:
            messages.warning(self.request, ' '.join(error.messages))
            return response
        if clave:
            messages.info(
                self.request,
                f'Acceso al portal creado. Usuario: {user.username} · '
                f'Contraseña temporal: {clave} · '
                f'Se muestra una sola vez; el dueño deberá cambiarla al ingresar.',
            )
        return response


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


class DuenioSuspenderView(FormView):
    form_class = SuspensionForm
    template_name = 'duenios/duenio_suspender.html'

    def dispatch(self, request, *args, **kwargs):
        self.duenio = get_object_or_404(Duenio, pk=kwargs['pk'])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['duenio'] = self.duenio
        return context      

    def form_valid(self, form):
        self.duenio.activo = False
        self.duenio.fecha_suspension = timezone.now()
        self.duenio.motivo_suspension = form.cleaned_data['motivo']
        self.duenio.save()
        messages.success(self.request, 'El dueño fue suspendido.')
        return redirect('duenios:detalle', pk=self.duenio.pk) 


class DuenioReactivarView(View):
    def post(self, request, pk):
        duenio = get_object_or_404(Duenio, pk=pk)
        duenio.activo = True
        duenio.fecha_suspension = None
        duenio.motivo_suspension = ''
        duenio.save()
        messages.success(request, 'El dueño fue reactivado.')
        return redirect('duenios:detalle', pk=duenio.pk)
        