from django.contrib.auth import login
from django.shortcuts import redirect, render

from cancha.models import Cancha

from .forms import RegistroForm


def inicio(request):
    canchas_destacadas = Cancha.objects.select_related('sede').order_by('?')[:3]
    return render(request, 'inicio.html', {'canchas_destacadas': canchas_destacadas})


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
