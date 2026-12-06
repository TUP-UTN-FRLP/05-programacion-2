from django.db import models


from .validaciones import validar_cliente, validar_dni, validar_nombre, validar_telefono


class Cliente(models.Model):
    nombre = models.CharField(max_length=100, validators=[validar_nombre])
    apellido = models.CharField(max_length=100, validators=[validar_nombre])
    telefono = models.CharField(max_length=20, validators=[validar_telefono])
    dni = models.CharField(max_length=8, validators=[validar_dni])

    class Meta:
        verbose_name = 'Cliente'
        verbose_name_plural = 'Clientes'
        ordering = ['apellido', 'nombre']

    def clean(self):
        validar_cliente(self)

    def save(self, *args, **kwargs):
        self.full_clean()  # Llama al método clean() antes de guardar
        super().save(*args, **kwargs)

    @property
    def zona_de_busqueda(self):
        """Localidad usada por defecto para buscar canchas: la actual si la
        hay, si no la de residencia."""
        return self.ubicacion_actual or self.localidad

    def __str__(self):
        return f'{self.nombre} {self.apellido} (DNI: {self.dni})'
