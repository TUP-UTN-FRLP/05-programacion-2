from django.shortcuts import get_object_or_404, redirect, render
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.db.models import Q
from django.db.models.functions import Collate, Length
from gimnasio.paginacion import ordenar, paginar
from gimnasio.permisos import permiso_requerido
from .forms import SocioForm
from .models import Socio


APELLIDO = Collate('apellido', 'espanol')
NOMBRE = Collate('nombre', 'espanol')
COLUMNAS = {
    'apellido': [APELLIDO, NOMBRE],
    'nombre': [NOMBRE, APELLIDO],
    'dni': [Length('dni'), 'dni'],
    'telefono': ['telefono'],
    'alta': ['fecha_alta', 'pk'],
}


@permiso_requerido('socios.view_socio')
def lista_socios(request):
    ver_bajas = request.GET.get('ver') == 'bajas'
    buscar = request.GET.get('buscar', '').strip()
    socios = Socio.objects.filter(activo=not ver_bajas)
    if buscar:
        socios = socios.filter(
            Q(dni__icontains=buscar)
            | Q(apellido__icontains=buscar)
            | Q(telefono__icontains=buscar)
        )
    return render(request, 'socios/lista.html', {
        'socios': paginar(
            request, ordenar(request, socios, COLUMNAS, '-alta')
        ),
        'ver_bajas': ver_bajas,
        'buscar': buscar,
    })


@permiso_requerido('socios.add_socio')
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


@permiso_requerido('socios.change_socio')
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


@permiso_requerido('socios.change_socio')
def baja_socio(request, pk):
    socio = get_object_or_404(Socio, pk=pk, activo=True)
    if request.method == 'POST':
        socio.activo = False
        socio.save()
        return redirect('socios:lista')
    return render(request, 'socios/confirmar_baja.html', {'socio': socio})


@permiso_requerido('socios.change_socio')
@require_POST
def alta_socio(request, pk):
    socio = get_object_or_404(Socio, pk=pk, activo=False)
    socio.activo = True
    socio.save()
    messages.success(request, f'{socio} volvió a estar activo.')
    return redirect('socios:lista')
