from django.conf import settings
from django.contrib.auth.models import User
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
validar_telefono = RegexValidator(
    r'^\d{8,15}$',
    'El telefono debe tener entre 8 y 15 numeros, sin espacios.',
)


class Sexo(models.TextChoices):
    FEMENINO = 'F', 'Femenino'
    MASCULINO = 'M', 'Masculino'


class Socio(models.Model):
    nombre = models.CharField(max_length=100, validators=[solo_letras])
    apellido = models.CharField(max_length=100, validators=[solo_letras])
    dni = models.CharField(
        max_length=10, unique=True, validators=[validar_dni]
    )
    sexo = models.CharField(max_length=1, choices=Sexo.choices, blank=True)
    telefono = models.CharField(
        max_length=15, validators=[validar_telefono]
    )
    mail = models.EmailField()
    fecha_alta = models.DateField(auto_now_add=True)
    activo = models.BooleanField(default=True)
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    clave_cambiada = models.BooleanField(default=False, editable=False)

    def save(self, *args, **kwargs):
        self.nombre = self.nombre.strip().title()
        self.apellido = self.apellido.strip().title()
        if self.activo and not self.usuario:
            self.crear_usuario()
        super().save(*args, **kwargs)
        if self.usuario and self.usuario.is_active != self.activo:
            self.usuario.is_active = self.activo
            self.usuario.save()

    def crear_usuario(self):
        if not User.objects.filter(username=self.dni).exists():
            self.usuario = User.objects.create_user(
                username=self.dni, password=self.dni
            )
            self.clave_cambiada = False

    def __str__(self):
        return f"{self.apellido}, {self.nombre}"
