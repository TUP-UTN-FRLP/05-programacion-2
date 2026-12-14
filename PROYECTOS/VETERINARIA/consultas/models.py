from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Vacuna(models.Model):
    nombre = models.CharField(max_length=100, unique=True)

    class Meta:
        verbose_name = 'vacuna'
        verbose_name_plural = 'vacunas'
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class Medicamento(models.Model):
    nombre = models.CharField(max_length=100, unique=True)

    class Meta:
        verbose_name = 'medicamento'
        verbose_name_plural = 'medicamentos'
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class Consulta(models.Model):
    """Historia clinica. La mascota, el veterinario, la fecha y el motivo salen del turno."""

    # Uno a uno: un turno tiene 0 o 1 consulta (los pendientes y cancelados no tienen).
    turno = models.OneToOneField(
        'turnos.Turno',
        on_delete=models.PROTECT,
        related_name='consulta',
    )
    diagnostico = models.TextField('diagnostico', blank=True)
    importe = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0.01)],
    )

    class Meta:
        verbose_name = 'consulta'
        verbose_name_plural = 'consultas'
        ordering = ['-turno__fecha_hora']

    def clean(self):
        errores = {}
        if self.turno_id:
            from turnos.models import Turno

            if self.turno.fecha_hora > timezone.now():
                errores['turno'] = 'La fecha del turno no puede ser futura para registrar una consulta.'

            if self.pk is None:
                if self.turno.estado != Turno.Estado.PENDIENTE:
                    errores['turno'] = 'Solo un turno pendiente puede generar una consulta.'
                elif not self.turno.mascota.activa:
                    errores['turno'] = 'La mascota esta inactiva: no puede recibir consultas nuevas.'

        if errores:
            raise ValidationError(errores)

    def save(self, *args, **kwargs):
        from turnos.models import Turno

        es_nueva = self.pk is None
        super().save(*args, **kwargs)
        # Regla: al registrar la consulta, el turno pasa a atendido.
        if es_nueva and self.turno.estado == Turno.Estado.PENDIENTE:
            self.turno.estado = Turno.Estado.ATENDIDO
            self.turno.save(update_fields=['estado'])

    def __str__(self):
        return f'Consulta de {self.turno.mascota.nombre} ({self.turno.fecha_hora:%d/%m/%Y})'


class VacunaAplicada(models.Model):
    consulta = models.ForeignKey(
        Consulta,
        on_delete=models.PROTECT,
        related_name='vacunas_aplicadas',
    )
    vacuna = models.ForeignKey(
        Vacuna,
        on_delete=models.PROTECT,
        related_name='aplicaciones',
    )
    fecha_refuerzo = models.DateField('fecha de refuerzo', null=True, blank=True)

    class Meta:
        verbose_name = 'vacuna aplicada'
        verbose_name_plural = 'vacunas aplicadas'

    def clean(self):
        if self.fecha_refuerzo and self.consulta_id:
            fecha_consulta = self.consulta.turno.fecha_hora.date()
            if self.fecha_refuerzo <= fecha_consulta:
                raise ValidationError({
                    'fecha_refuerzo': 'La fecha de refuerzo tiene que ser posterior a la fecha de la consulta.'
                })

    def __str__(self):
        return f'{self.vacuna} ({self.consulta.turno.fecha_hora:%d/%m/%Y})'


class Tratamiento(models.Model):
    consulta = models.ForeignKey(
        Consulta,
        on_delete=models.PROTECT,
        related_name='tratamientos',
    )
    medicamento = models.ForeignKey(
        Medicamento,
        on_delete=models.PROTECT,
        related_name='tratamientos',
    )
    dosis = models.CharField(max_length=100)
    duracion_dias = models.PositiveIntegerField('duracion (dias)')

    class Meta:
        verbose_name = 'tratamiento'
        verbose_name_plural = 'tratamientos'

    def __str__(self):
        return f'{self.medicamento} - {self.dosis} por {self.duracion_dias} dias'
