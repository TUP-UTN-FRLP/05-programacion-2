from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import render


def inicio(request):
    return render(request, 'inicio.html', {'titulo': 'Bienvenido'})


@staff_member_required
def gestion(request):
    return render(request, 'gestion.html')
