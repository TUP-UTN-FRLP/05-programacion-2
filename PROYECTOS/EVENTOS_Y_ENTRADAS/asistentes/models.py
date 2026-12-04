from django.db import models

# Create your models here.

class Asistente(models.Model):
    nombre = models.CharField(max_length=100)
    dni = models.CharField(max_length=8, unique=True)
    email = models.EmailFieldField(max_length=50, blank=True)


class AsistenteRegular(Asistente):
    pass


class AsistenteVip(Asistente):
    codigo = models.CharField(max_length=7, unique=True)

