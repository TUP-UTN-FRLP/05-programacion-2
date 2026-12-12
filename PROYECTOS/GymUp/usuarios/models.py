from django.db import models
from datetime import date
from django.contrib.auth.models import User
# Create your models here.
class Persona (models.Model):
    """"
    Clase abstracta base. No genera una tabla en la base de datos,
    pero transfiere sus campos y comportamiento a Socios y Profesor (Herencia).
    """
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        verbose_name="Usuario del sistema"
    )
    dni = models.CharField(max_length=15, unique=True, vorbose_name="DNI")
    nombre = models.CharField(max_length=50, verbose_name="Nombre")
    apellido = models.CharField(max_length=50, verbose_name="Apellido")
    mail = models.EmailField(max_length=100, unique=True, verbose_name="Correo electrónico")
    telefono = models.CharField(max_length=20, blank=True, null=True, verbose_name="Teléfono")

    class Meta:
        abstract = True
        ordering = ['apellido', 'nombre']

    def __str__(self):
        return f"{self.apellido}, {self.nombre} (DNI: {self.dni})"

class socio(Persona):
    """"
    Entidad hija que representa al representar al alumno del gimnasio.
    Hereda todos los campos de Persona.
    """
    fecha_nacimiento = models.DateField(verbose_name="Fecha de nacimiento")
    fecha_inscripcion = models.DateField(auto_now_add=True, verbose_name="Fecha de inscripcion")

    class Meta:
        verbose_name = "Socio"
        verbose_name_plural = "Socios"

    @property
    def edad(self):
        """Calcula la edad dinamicamente sin almacenarla en BD"""
        hoy = date.today()
        return hoy.year - self.fecha_nacimiento.year - ((hoy.month, hoy.day) < (self.fecha_nacimiento.month, self.fecha_nacimiento.day))

class Profesor(Persona):
    """"
    Entidad hija que representa al profesor del gimnasio.
    Hereda todos los campos de Persona.
    """
    especialidad = models.CharField(
        max_length=100,
        default = "Musculación",
        blank=True,
        verbose_name="Especialidad"
    )
    class Meta:
        verbose_name = "Profesor"
        verbose_name_plural = "Profesores"