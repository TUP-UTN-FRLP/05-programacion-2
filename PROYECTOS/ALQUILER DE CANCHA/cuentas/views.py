from django.contrib.auth import login
from django.shortcuts import redirect, render
from django.views.generic import TemplateView

from cancha.models import Cancha
from cliente.models import Cliente
from reserva.models import Reserva

from .forms import RegistroForm
from .permisos import AdminRequiredMixin, es_administrador


def inicio(request):
    canchas_destacadas = Cancha.objects.select_related('sede').order_by('?')[:3]
    return render(request, 'inicio.html', {'canchas_destacadas': canchas_destacadas})


def post_login(request):
    """A dónde manda Django al usuario justo después de loguearse (LOGIN_REDIRECT_URL)."""
    if es_administrador(request.user):
        return redirect('dashboard')
    return redirect('inicio')


class DashboardView(AdminRequiredMixin, TemplateView):
    template_name = 'cuentas/dashboard.html'

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['total_canchas'] = Cancha.objects.count()
        ctx['total_clientes'] = Cliente.objects.count()
        ctx['total_reservas'] = Reserva.objects.count()
        ctx['reservas_pendientes'] = Reserva.objects.filter(estado=Reserva.Estado.PENDIENTE).count()
        ctx['reservas_confirmadas'] = Reserva.objects.filter(estado=Reserva.Estado.CONFIRMADA).count()
        ctx['reservas_recientes'] = (
            Reserva.objects.select_related('cliente', 'cancha').order_by('-fecha_creacion')[:5]
        )
        return ctx


def registro(request):
    if request.user.is_authenticated:
        return redirect('inicio')

    if request.method == 'POST':
        form = RegistroForm(request.POST)
        if form.is_valid():
            usuario = form.save()
            login(request, usuario)
            return redirect('inicio')
    else:
        form = RegistroForm()

    return render(request, 'cuentas/registro.html', {'form': form})
