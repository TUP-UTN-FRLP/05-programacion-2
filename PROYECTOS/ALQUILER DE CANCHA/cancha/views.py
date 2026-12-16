from django.shortcuts import get_object_or_404, redirect, render

from cuentas.permisos import admin_required

from .models import Cancha
from .forms import CanchaForm
from geografia.models import Ciudad, Sede

def listar_canchas(req):
    canchas = Cancha.objects.select_related('sede', 'sede__ciudad').all()

    ciudad_id = req.GET.get('ciudad')
    sede_id = req.GET.get('sede')
    deporte = req.GET.get('deporte')

    if ciudad_id:
        canchas = canchas.filter(sede__ciudad_id=ciudad_id)
    if sede_id:
        canchas = canchas.filter(sede_id=sede_id)
    if deporte:
        canchas = canchas.filter(deporte=deporte)

    ciudades = Ciudad.objects.all().order_by('nombre')
    sedes = Sede.objects.all().order_by('nombre')
    if ciudad_id:
        sedes = sedes.filter(ciudad_id=ciudad_id)
    deportes = Cancha.objects.order_by('deporte').values_list('deporte', flat=True).distinct()

    return render(req, 'cancha/listar_canchas.html', {
        'canchas': canchas,
        'ciudades': ciudades,
        'sedes': sedes,
        'deportes': deportes,
        'ciudad_seleccionada': ciudad_id,
        'sede_seleccionada': sede_id,
        'deporte_seleccionado': deporte,
    })

@admin_required
def crear_cancha(req):
    if req.method == 'POST':
        form = CanchaForm(req.POST)
        if form.is_valid():
            form.save()
            return redirect('cancha:lista')
    else:
        form = CanchaForm()
    return render(req, 'cancha/crear_cancha.html', {'form': form})

@admin_required
def editar_cancha(req, pk):
    cancha = get_object_or_404(Cancha, pk=pk)
    if req.method == 'POST':
        form = CanchaForm(req.POST, instance=cancha)
        if form.is_valid():
            form.save()
            return redirect('cancha:lista')
    else:
        form = CanchaForm(instance=cancha)
    return render(req, 'cancha/editar_cancha.html', {'form': form})

@admin_required
def eliminar_cancha(req, pk):
    cancha = get_object_or_404(Cancha, pk=pk)
    if req.method == 'POST':
        cancha.delete()
        return redirect('cancha:lista')
    return render(req, 'cancha/eliminar_cancha.html', {'cancha': cancha})