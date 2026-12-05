from django.shortcuts import render
from .models import Socio


def lista_socios(request):
    socios = Socio.objects.filter(activo=True).order_by('apellido', 'nombre')
    return render(request, 'socios/lista.html', {'socios': socios})
