from django.shortcuts import render


def inicio(request):
    return render(request, "sistema_gestion_babel/inicio.html")
