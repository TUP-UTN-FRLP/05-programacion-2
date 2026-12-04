from django.db import models

# Create your models here.

# asistente, evento, codigo y estado (usado o no)

class Ticket(models.Model):
    asistente = models.ForeignKey('asistentes.Asistente', on_delete=models.PROTECT)
    evento = models.ForeignKey('eventos.Evento', on_delete=models.PROTECT)
    codigo = models.IntegerField(max_length=6, unique=True)
    estado = models.BooleanField(default=False)

