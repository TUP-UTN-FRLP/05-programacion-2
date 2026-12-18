from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Turno(models.Model):

    class Estado(models.TextChoices):
        PENDIENTE = 'PENDIENTE', 'Pendiente'
        ATENDIDO = 'ATENDIDO', 'Atendido'
        CANCELADO = 'CANCELADO', 'Cancelado'

    mascota = models.ForeignKey(
        'mascotas.Mascota',
        on_delete=models.PROTECT,
        related_name='turnos',
    )
    veterinario = models.ForeignKey(
        'veterinarios.Veterinario',
        on_delete=models.PROTECT,
        related_name='turnos',
    )
    # Quien saco el turno: el duenio desde el portal o alguien del personal (opcional).
    creado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='turnos_creados',
    )
    fecha_hora = models.DateTimeField('fecha y hora de inicio')
    motivo = models.CharField(max_length=200)
    estado = models.CharField(
        max_length=10,
        choices=Estado.choices,
        default=Estado.PENDIENTE,
    )
    es_guardia = models.BooleanField('atención de guardia', default=False)

    class Meta:
        verbose_name = 'turno'
        verbose_name_plural = 'turnos'
        ordering = ['-fecha_hora']
        constraints = [
            # Un veterinario no puede tener dos turnos activos en el mismo bloque.
            # Los cancelados no cuentan: su horario vuelve a quedar libre.
            models.UniqueConstraint(
                fields=['veterinario', 'fecha_hora'],
                condition=~models.Q(estado='CANCELADO'),
                name='un_turno_por_bloque_y_veterinario',
                violation_error_message='Ese horario ya está ocupado. Elegí otro.',
            ),
        ]

    def clean(self):
        errores = {}

        # 1) La hora de inicio cae en la grilla de bloques fijos y no es pasada al crear.
        if self.fecha_hora and not self.es_guardia:
            if self.pk is None and self.fecha_hora < timezone.now():
                errores['fecha_hora'] = 'No se puede crear un turno en una fecha y hora pasada.'

            hora = timezone.localtime(self.fecha_hora) if timezone.is_aware(self.fecha_hora) else self.fecha_hora
            minutos_del_dia = hora.hour * 60 + hora.minute
            duracion = settings.DURACION_TURNO_MINUTOS
            if minutos_del_dia % duracion or hora.second or hora.microsecond:
                errores['fecha_hora'] = f'El turno tiene que empezar en un bloque de {duracion} minutos.'

        # 2) Una mascota inactiva no recibe turnos nuevos.
        if self.pk is None and self.mascota_id and not self.mascota.activa:
            errores['mascota'] = 'La mascota esta inactiva: no puede recibir turnos nuevos.'

        # 3) Atendido y Cancelado no vuelven atras.
        if self.pk is not None:
            estado_anterior = Turno.objects.filter(pk=self.pk).values_list('estado', flat=True).first()
            if estado_anterior and estado_anterior != self.Estado.PENDIENTE and estado_anterior != self.estado:
                errores['estado'] = 'Un turno atendido o cancelado no puede cambiar de estado.'

        # 4) Solo un turno atendido puede tener consulta.
        if self.estado != self.Estado.ATENDIDO and hasattr(self, 'consulta'):
            errores.setdefault('estado', 'Este turno ya tiene una consulta cargada: tiene que quedar como atendido.')

        if errores:
            raise ValidationError(errores)

    def __str__(self):
        fecha = timezone.localtime(self.fecha_hora) if timezone.is_aware(self.fecha_hora) else self.fecha_hora
        return f'{fecha:%d/%m/%Y %H:%M} - {self.mascota.nombre} con {self.veterinario.apellido}'
