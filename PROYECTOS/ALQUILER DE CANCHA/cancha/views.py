from django.shortcuts import render
from .models import Cancha
from django.http import HttpResponse

def listar_canchas(req):
    cancha = Cancha.objects.all()
    return HttpResponse(cancha)