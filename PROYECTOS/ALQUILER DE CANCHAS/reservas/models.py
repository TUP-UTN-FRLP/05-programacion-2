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


    class Meta:
        verbose_name = "Reserva"
        verbose_name_plural = "Reservas"
        ordering = ["-fecha", "-hora_inicio"] #orden de reserva por fecha y hora de inicio

    def clean(self):
        super().clean()

        if not self.fecha or not self.hora_inicio or not self.cancha_id:
            return  # no se puede validar si faltan datos 

        if self.cancha.estado != self.cancha.Estado.HABILITADA:
            raise ValidationError(
                "La cancha no está habilitada para reservas.")
                    #mensaje de error
        
        if not self.duracion_horas or self.duracion_horas < 1:
            raise ValidationError(
                "La duración de la reserva debe ser al menos 1 hora.")
                    #mensaje de error
        

        inicio = datetime.combine(self.fecha, self.hora_inicio)
        fin = inicio + timedelta(hours=self.duracion_horas)
                    # calculo de la hora de fin de la reserva sumando la 
                    # duracion en horas a la hora de inicio

        if fin.date() > self.fecha:
            raise ValidationError(
                "La reserva no puede extenderse a otro día.")
                    #mensaje de error

        if self.estado == self.Estado.CANCELADA:
            return  # no se valida si la reserva está cancelada xq no ocupa horario

        reservas_dia = Reserva.objects.filter(
            cancha_id=self.cancha_id,
            fecha=self.fecha,
        ).exclude(estado=self.Estado.CANCELADA)
                #excluye las reservas canceladas de la validación

        if self.pk:
            reservas_dia = reservas_dia.exclude(pk=self.pk)
                    #excluye la reserva actual de la validación 
                    #  para evitar conflictos consigo misma

        for reserva in reservas_dia:
            inicio_existente = datetime.combine(
                reserva.fecha, reserva.hora_inicio)
            fin_existente = inicio_existente + timedelta(
                hours=reserva.duracion_horas)
                    # calculo de la hora de fin de la reserva existente sumando 
                    # la duracion en horas a la hora de inicio

            if inicio < fin_existente and fin > inicio_existente:
                raise ValidationError(
                    "La reserva se superpone con otra reserva existente.")
                        #mensaje de error


    def save(self, *args, **kwargs):
        self.full_clean()  # validar antes de guardar
        super().save(*args, **kwargs)


    @property
    def hora_fin(self):
        inicio = datetime.combine(self.fecha, self.hora_inicio)
        return (inicio + timedelta(hours=self.duracion_horas)).time()
            # calculo de la hora de fin de la reserva sumando la 
            # duracion en horas a la hora de inicio

    @property
    def monto_total(self):
        return self.cancha.precio_hora * self.duracion_horas
            #calculo del monto total de la reserva multiplicando el
            #precio por hora de la cancha por la duracion en horas de la reserva

    def __str__(self):
        return (
            f"{self.cancha.nombre} - {self.usuario.username} - {self.fecha} {self.hora_inicio} - {self.estado}"
        ) # representación de la reserva con cancha, usuario, fecha, hora de inicio y estado
    