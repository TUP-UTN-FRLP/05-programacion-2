from django.shortcuts import get_object_or_404, redirect, render
from django.contrib.admin.views.decorators import staff_member_required
from .forms import SocioForm
from .models import Socio


@staff_member_required
def lista_socios(request):
    socios = Socio.objects.filter(activo=True).order_by('apellido', 'nombre')
    return render(request, 'socios/lista.html', {'socios': socios})


@staff_member_required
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


@staff_member_required
def editar_socio(request, pk):
    socio = get_object_or_404(Socio, pk=pk, activo=True)
    if request.method == 'POST':
        form = SocioForm(request.POST, instance=socio)
        if form.is_valid():
            form.save()
            return redirect('socios:lista')
    else:
        form = SocioForm(instance=socio)
    return render(
        request, 'socios/form.html', {'form': form, 'titulo': 'Editar socio'}
    )


@staff_member_required
def baja_socio(request, pk):
    socio = get_object_or_404(Socio, pk=pk, activo=True)
    if request.method == 'POST':
        socio.activo = False
        socio.save()
        return redirect('socios:lista')
    return render(request, 'socios/confirmar_baja.html', {'socio': socio})
