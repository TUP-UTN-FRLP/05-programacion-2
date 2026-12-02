"""Vistas de la aplicación espacios."""

from django.shortcuts import render
from .models import EspacioTrabajo


def catalogo_espacios(request):
    """Muestra el listado público de espacios físicos del coworking."""
    espacios = EspacioTrabajo.objects.filter(disponible=True)
    return render(request, 'base/landing.html', {'espacios': espacios})
