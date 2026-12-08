from django.shortcuts import render
from .models import Cancha
from django.http import HttpResponse
from .forms import CanchaForm
from django.shortcuts import redirect


def listar_canchas(req):
    cancha = Cancha.objects.all()
    return render(req, 'cancha/listar_canchas.html', {'canchas': cancha})


def crear_cancha(req):
    if req.method == 'POST':
        form = CanchaForm(req.POST)
        if form.is_valid():
            form.save()
            return redirect('listar_canchas')
    else:
        form = CanchaForm()
    return render(req, 'cancha/crear_cancha.html', {'form': form})


def editar_cancha(req, pk):
    cancha = Cancha.objects.get(pk = pk)
    if req.method == 'POST':
        form = CanchaForm(req.POST, instance=cancha)
        if form.is_valid():
            form.save()
            return redirect('listar_canchas')
    else:
        form = CanchaForm(instance=cancha)
    return render(req, 'cancha/editar_cancha.html', {'form': form})


def eliminar_cancha(req, pk):
    cancha = Cancha.objects.get(pk = pk)
    if req.method == 'POST':
        cancha.delete()
        return redirect('listar_canchas')
    return render(req, 'cancha/eliminar_cancha.html', {'cancha': cancha})
