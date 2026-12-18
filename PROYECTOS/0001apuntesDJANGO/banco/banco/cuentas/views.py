from django.http import HttpResponse
from django.shortcuts import render


def inicio(request):
    return HttpResponse("Hola mundo", content_type="text/plain; charset=utf-8")


def saludo(request):
    return render(request, "cuentas/saludo.html", {"nombre": "Ana"})
