from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect
from django.utils import timezone
from django.db.models import Sum
from django.views.generic import CreateView, DetailView, FormView, ListView

from unidades.models import Unidad

from . import servicios
from .forms import ExpensaForm, GenerarExpensasForm
from .models import Expensa


class ExpensaListView(ListView):
    model = Expensa

    def get_queryset(self):
        expensas = Expensa.objects.select_related('unidad__titular')
        estado = self.request.GET.get('estado')
        if estado == 'pagadas':
            expensas = expensas.filter(pagada=True)
        elif estado == 'impagas':
            expensas = expensas.filter(pagada=False)
        return expensas

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['estado'] = self.request.GET.get('estado', '')
        return contexto


class ExpensaDetailView(DetailView):
    model = Expensa

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['deuda_unidad'] = servicios.deuda_de_unidad(self.object.unidad)
        return contexto


class ExpensaCreateView(CreateView):
    model = Expensa
    form_class = ExpensaForm

    def get_initial(self):
        hoy = timezone.localdate()
        return {'mes': hoy.month, 'anio': hoy.year}

    def form_valid(self, form):
        try:
            self.object = servicios.crear_expensa(**form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
            return self.form_invalid(form)
        messages.success(self.request, f'Expensa {self.object} registrada.')
        return redirect('expensas:detalle', pk=self.object.pk)


class RegistrarPagoView(DetailView):
    model = Expensa
    template_name = 'expensas/expensa_confirmar_pago.html'

    def post(self, request, *args, **kwargs):
        expensa = self.get_object()
        try:
            servicios.registrar_pago(expensa)
        except ValidationError as error:
            messages.error(request, error.messages[0])
        else:
            messages.success(request, f'Pago de la expensa {expensa} registrado.')
        return redirect('expensas:detalle', pk=expensa.pk)


class GenerarExpensasView(FormView):
    form_class = GenerarExpensasForm
    template_name = 'expensas/expensa_generar.html'

    def get_initial(self):
        hoy = timezone.localdate()
        return {'mes': hoy.month, 'anio': hoy.year}

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        unidades = Unidad.objects.select_related('titular')
        contexto['unidades'] = unidades
        contexto['suma_porcentajes'] = unidades.aggregate(total=Sum('porcentaje'))['total'] or 0
        return contexto

    def form_valid(self, form):
        try:
            resultado = servicios.generar_expensas_del_mes(**form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
            return self.form_invalid(form)

        periodo = f"{form.cleaned_data['mes']:02d}/{form.cleaned_data['anio']}"
        if resultado.creadas:
            messages.success(
                self.request, f'Se generaron {len(resultado.creadas)} expensas de {periodo}.'
            )
        else:
            messages.warning(self.request, f'No se generó ninguna expensa de {periodo}.')
        if resultado.salteadas:
            unidades = ', '.join(str(u) for u in resultado.salteadas)
            messages.info(self.request, f'Ya tenían expensa de {periodo}: {unidades}.')
        if resultado.sin_porcentaje:
            unidades = ', '.join(str(u) for u in resultado.sin_porcentaje)
            messages.info(self.request, f'Sin porcentaje asignado (no se generó): {unidades}.')
        return redirect('expensas:lista')
