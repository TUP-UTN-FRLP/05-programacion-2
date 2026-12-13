from datetime import datetime, timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models



class Reserva(models.Model):
    class Estado(models.TextChoices):      #clase reserva con sus 3 estados
        PENDIENTE = "PENDIENTE", "Pendiente"
        CONFIRMADA = "CONFIRMADA", "Confirmada"
        CANCELADA = "CANCELADA", "Cancelada"

        #usuario
        #cancha
        #fecha
        #hora_inicio
        #duracion_horas
        #estado
        #fecha_hora_creacion

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reservas",
        ) #fk de usuario a reserva

    cancha = models.ForeignKey(
        "canchas.Cancha",
        on_delete=models.PROTECT,
        related_name="reservas",
        ) #fk de cancha a reserva

    fecha = models.DateField() #fecha de reserva
    
    hora_inicio = models.TimeField() #hora de inicio de reserva

    duracion_horas = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1)]) #duracion de reserva

    estado = models.CharField(
        max_length=20,
        choices=Estado.choices,
        default=Estado.PENDIENTE
    ) #estado de reserva

    fecha_hora_creacion = models.DateTimeField(
        auto_now_add=True) #fecha y hora de creación de reserva

    