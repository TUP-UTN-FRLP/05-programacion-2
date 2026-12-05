from django.core.validators import RegexValidator
from django.db import models

solo_letras = RegexValidator(
    r"^[^\W\d_]+(?:[ '-][^\W\d_]+)*$",
    'Se permiten letras, espacios, apostrofes y guiones.',
)
validar_dni = RegexValidator(
    r'^\d{7,8}$',
    'El DNI debe tener 7 u 8 numeros.',
)


class Socio(models.Model):
    nombre = models.CharField(max_length=100, validators=[solo_letras])
    apellido = models.CharField(max_length=100, validators=[solo_letras])
    dni = models.CharField(
        max_length=10, unique=True, validators=[validar_dni]
    )
    fecha_alta = models.DateField(auto_now_add=True)
    activo = models.BooleanField(default=True)

    def save(self, *args, **kwargs):
        self.nombre = self.nombre.strip().title()
        self.apellido = self.apellido.strip().title()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.apellido}, {self.nombre}"
