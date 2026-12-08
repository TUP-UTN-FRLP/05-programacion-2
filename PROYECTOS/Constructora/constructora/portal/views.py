from django.shortcuts import render
from obras.models import Edificio


def inicio(request):
    """
    Directorio público del portal.
    Lista todos los edificios y sus unidades cargadas para dar acceso a la vista del comprador.
    """
    edificios = Edificio.objects.prefetch_related('unidades').all()
    return render(request, 'portal/inicio.html', {'edificios': edificios})
