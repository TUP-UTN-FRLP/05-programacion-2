#models de /tickets

from django.db import models

class Ticket(models.Model):
    asistente = models.ForeignKey('asistentes.Asistente', on_delete=models.PROTECT)
    evento = models.ForeignKey('eventos.Evento', on_delete=models.PROTECT)
    codigo = models.CharField(max_length=6, unique=True)
    estado = models.BooleanField(default=False)

def __str__(self):
    return f"Ticket {self.codigo} — {self.asistente} @ {self.evento}"
    
def usar(self):
    if self.estado:
        raise ValueError("Este ticket ya fue utilizado.")
    self.estado = True
    
@property
def estado(self):
    return self.estado        
