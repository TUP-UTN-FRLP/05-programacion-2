from django.db import models


class Comprador(models.Model):
    """
    Representa a una persona física o jurídica que adquiere unidades funcionales.
    Campos obligatorios: nombre, dni (único) y email.
    Campos opcionales: telefono y notas.
    """
    nombre = models.CharField('Nombre y apellido / Razón social', max_length=120)
    dni = models.CharField('DNI o CUIT', max_length=30, unique=True)
    email = models.EmailField('Correo electrónico')
    telefono = models.CharField('Teléfono', max_length=50, blank=True, default='')
    notas = models.CharField('Domicilio / Notas', max_length=250, blank=True, default='')

    class Meta:
        ordering = ['nombre']
        verbose_name = 'Comprador'
        verbose_name_plural = 'Compradores'

    def __str__(self):
        return f'{self.nombre} ({self.dni})'

    @property
    def tiene_unidades(self):
        """Indica si el comprador ya posee al menos una unidad adjudicada."""
        return self.unidades.exists()

    def puede_eliminarse(self):
        """Regla de integridad: solo se puede borrar si no tiene unidades adjudicadas."""
        return not self.tiene_unidades
