from django.shortcuts import get_object_or_404, redirect, render
from .forms import SocioForm
from .models import Socio


def lista_socios(request):
    socios = Socio.objects.filter(activo=True).order_by('apellido', 'nombre')
    return render(request, 'socios/lista.html', {'socios': socios})


def crear_socio(request):
    if request.method == 'POST':
        form = SocioForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('socios:lista')
    else:
        form = SocioForm()
    return render(
        request, 'socios/form.html', {'form': form, 'titulo': 'Nuevo socio'}
    )
