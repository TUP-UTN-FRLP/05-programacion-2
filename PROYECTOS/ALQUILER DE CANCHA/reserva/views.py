from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from cuentas.permisos import AdminRequiredMixin

from .forms import ReservaForm
from .models import Reserva


class ReservaListView(AdminRequiredMixin, ListView):
    model = Reserva
    template_name = "reserva/reserva_list.html"
    context_object_name = "reservas"
    paginate_by = 10

    def get_queryset(self):
        queryset = (
            Reserva.objects.select_related("cliente", "cancha")
            .all()
            .order_by("fecha", "hora_inicio")
        )

        estado = self.request.GET.get("estado")
        fecha = self.request.GET.get("fecha")
        cancha = self.request.GET.get("cancha")
        cliente = self.request.GET.get("cliente")

        if estado:
            queryset = queryset.filter(estado=estado)

        if fecha:
            queryset = queryset.filter(fecha=fecha)

        if cancha:
            queryset = queryset.filter(cancha_id=cancha)

        if cliente:
            queryset = queryset.filter(cliente_id=cliente)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["estados"] = Reserva.Estado.choices
        context["estado_seleccionado"] = self.request.GET.get("estado", "")
        context["fecha_seleccionada"] = self.request.GET.get("fecha", "")
        return context


class ReservaDetailView(AdminRequiredMixin, DetailView):
    model = Reserva
    template_name = "reserva/reserva_detail.html"
    context_object_name = "reserva"

    def get_queryset(self):
        return Reserva.objects.select_related("cliente", "cancha")


class ReservaCreateView(AdminRequiredMixin, CreateView):
    model = Reserva
    form_class = ReservaForm
    template_name = "reserva/reserva_form.html"
    success_url = reverse_lazy("reserva:reserva_list")

    def get_initial(self):
        initial = super().get_initial()
        cancha = self.request.GET.get("cancha")
        cliente = self.request.GET.get("cliente")
        if cancha:
            initial["cancha"] = cancha
        if cliente:
            initial["cliente"] = cliente
        return initial

    def form_valid(self, form):
        messages.success(self.request, "Reserva creada correctamente.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Revisá los datos ingresados.")
        return super().form_invalid(form)


class ReservaUpdateView(AdminRequiredMixin, UpdateView):
    model = Reserva
    form_class = ReservaForm
    template_name = "reserva/reserva_form.html"
    success_url = reverse_lazy("reserva:reserva_list")

    def form_valid(self, form):
        messages.success(self.request, "Reserva actualizada correctamente.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Revisá los datos ingresados.")
        return super().form_invalid(form)


class ReservaDeleteView(AdminRequiredMixin, DeleteView):
    model = Reserva
    template_name = "reserva/reserva_confirm_delete.html"
    success_url = reverse_lazy("reserva:reserva_list")

    def form_valid(self, form):
        messages.success(self.request, "Reserva eliminada correctamente.")
        return super().form_valid(form)


class ReservaConfirmarView(AdminRequiredMixin, View):
    def post(self, request, pk):
        reserva = get_object_or_404(Reserva, pk=pk)

        if reserva.estado == Reserva.Estado.PENDIENTE:
            reserva.estado = Reserva.Estado.CONFIRMADA
            reserva.save()
            messages.success(request, "Reserva confirmada correctamente.")
        else:
            messages.warning(request, "Solo se pueden confirmar reservas pendientes.")

        return redirect("reserva:reserva_detail", pk=reserva.pk)


class ReservaCancelarView(AdminRequiredMixin, View):
    def post(self, request, pk):
        reserva = get_object_or_404(Reserva, pk=pk)

        if reserva.estado in [Reserva.Estado.PENDIENTE, Reserva.Estado.CONFIRMADA]:
            reserva.estado = Reserva.Estado.CANCELADA
            reserva.save()
            messages.success(request, "Reserva cancelada correctamente.")
        else:
            messages.warning(request, "Esta reserva ya no puede cancelarse.")

        return redirect("reserva:reserva_detail", pk=reserva.pk)


class ReservaCompletarView(AdminRequiredMixin, View):
    def post(self, request, pk):
        reserva = get_object_or_404(Reserva, pk=pk)

        if reserva.estado == Reserva.Estado.CONFIRMADA:
            reserva.estado = Reserva.Estado.COMPLETADA
            reserva.save()
            messages.success(request, "Reserva marcada como completada.")
        else:
            messages.warning(request, "Solo se pueden completar reservas confirmadas.")

        return redirect("reserva:reserva_detail", pk=reserva.pk)
