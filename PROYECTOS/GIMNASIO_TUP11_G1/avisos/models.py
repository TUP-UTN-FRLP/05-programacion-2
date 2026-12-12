from django.db import models

from socios.models import Socio


class Tipo(models.TextChoices):
    MENSAJE = 'mensaje', 'Mensaje'
    CLASE_NUEVA = 'clase_nueva', 'Clase nueva'
    PROMOCION = 'promocion', 'Promoción'
    DESCUENTO = 'descuento', 'Descuento'
    CANCELACION = 'cancelacion', 'Clase cancelada'


class Aviso(models.Model):
    '''Lo que escribe el staff.'''
    tipo = models.CharField(
        max_length=20, choices=Tipo.choices, default=Tipo.MENSAJE
    )
    titulo = models.CharField('título', max_length=80)
    mensaje = models.TextField(max_length=500)
    fecha = models.DateTimeField(auto_now_add=True)


class Tipo(models.TextChoices):
    MENSAJE = 'mensaje', 'Mensaje'
    CLASE_NUEVA = 'clase_nueva', 'Clase nueva'
    PROMOCION = 'promocion', 'Promoción'
    DESCUENTO = 'descuento', 'Descuento'
    CANCELACION = 'cancelacion', 'Clase cancelada'
    CAMBIO = 'cambio', 'Cambio de clase'

    class Meta:
        ordering = ['-fecha', '-pk']
        # Permiso propio: sin él, solo se pueden mandar mensajes comunes
        permissions = [('elegir_tipo', 'Puede elegir el tipo de aviso')]

    def __str__(self):
        return self.titulo


class Notificacion(models.Model):
    '''El aviso que recibe cada socio, leído o sin leer.'''
    aviso = models.ForeignKey(
        Aviso, on_delete=models.CASCADE, related_name='notificaciones'
    )
    socio = models.ForeignKey(
        Socio, on_delete=models.CASCADE, related_name='notificaciones'
    )
    leida = models.BooleanField('leída', default=False)
    # El socio la limpió: no la ve más, pero el staff conserva la estadística
    oculta = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'notificación'
        verbose_name_plural = 'notificaciones'
        ordering = ['-aviso__fecha', '-pk']

    def __str__(self):
        return f'{self.aviso} - {self.socio}'
