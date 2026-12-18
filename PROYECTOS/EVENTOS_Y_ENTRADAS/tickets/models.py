import uuid

from django.db import models

from .validadores import validar_coherencia_uso


class Ticket(models.Model):
    asistente = models.ForeignKey('asistentes.Asistente', on_delete=models.CASCADE)
    evento = models.ForeignKey('eventos.Evento', on_delete=models.CASCADE, related_name='tickets')
    codigo = models.CharField(max_length=10, unique=True, blank=True)
    usado = models.BooleanField(default=False)
    fecha_uso = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [('asistente', 'evento')]

    def __str__(self):
        return f'{self.codigo} - {self.asistente} - {self.evento}'

    def clean(self):
        super().clean()
        validar_coherencia_uso(self.usado, self.fecha_uso)

    def _generar_codigo(self):
        while True:
            codigo = uuid.uuid4().hex[:10].upper()
            if not Ticket.objects.filter(codigo=codigo).exists():
                return codigo

    def save(self, *args, **kwargs):
        if not self.codigo:
            self.codigo = self._generar_codigo()
        super().save(*args, **kwargs)
