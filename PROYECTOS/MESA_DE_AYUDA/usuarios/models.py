from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.urls import reverse

# El legajo es numérico, de 4 a 8 dígitos. También es el nombre de usuario para ingresar.
validar_legajo = RegexValidator(
    regex=r"^\d{4,8}$",
    message="El legajo debe tener entre 4 y 8 dígitos numéricos.",
)


class Rol(models.Model):
    """Rol o área de un usuario: "Usuario externo", "Soporte", "Área Administrativa", etc.

    Los roles internos son el personal que atiende tickets (se les puede asignar
    y derivar tickets). Los externos solo abren y siguen sus propios tickets.
    """

    nombre = models.CharField(max_length=60, unique=True)
    descripcion = models.TextField(blank=True)
    interno = models.BooleanField(
        "personal interno",
        default=True,
        help_text="Marcalo si los usuarios con este rol atienden tickets (soporte u otras áreas).",
    )

    class Meta:
        verbose_name = "Rol"
        verbose_name_plural = "Roles"
        ordering = ["interno", "nombre"]

    def __str__(self):
        return self.nombre

    def get_absolute_url(self):
        return reverse("usuarios:rol_detalle", args=[self.pk])

    def clean(self):
        self.nombre = (self.nombre or "").strip()
        if not self.nombre:
            raise ValidationError({"nombre": "El nombre es obligatorio."})

        # No se puede pasar un rol de interno a externo (o al revés) si ya tiene usuarios:
        # dejaría tickets asignados a personas que no atienden tickets.
        if self.pk:
            anterior = Rol.objects.filter(pk=self.pk).values_list("interno", flat=True).first()
            if anterior is not None and anterior != self.interno and self.usuarios.exists():
                raise ValidationError({"interno": "No se puede cambiar si es interno o externo: el rol ya tiene usuarios."})


class Usuario(models.Model):
    """Persona que usa la mesa de ayuda.

    - Con rol externo: abre tickets y sigue los suyos.
    - Con rol interno (Soporte, Área Administrativa, ...): atiende, deriva y resuelve tickets.

    Cada Usuario está ligado a una cuenta de Django (``user``) que guarda la clave.
    """

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="usuario"
    )
    nombre = models.CharField(max_length=100)
    legajo = models.CharField(max_length=8, unique=True, validators=[validar_legajo])
    email = models.EmailField(unique=True)
    rol = models.ForeignKey(Rol, on_delete=models.PROTECT, related_name="usuarios")

    class Meta:
        verbose_name = "Usuario"
        verbose_name_plural = "Usuarios"
        ordering = ["nombre"]

    def __str__(self):
        return f"{self.nombre} ({self.legajo})"

    def get_absolute_url(self):
        return reverse("usuarios:detalle", args=[self.pk])

    @property
    def es_interno(self):
        return self.rol.interno

    @property
    def nombre_corto(self):
        """Primer nombre, para saludar."""
        return self.nombre.split()[0] if self.nombre else ""

    @property
    def iniciales(self):
        """Iniciales del nombre y el apellido (por ejemplo, 'RZ')."""
        partes = self.nombre.split()
        return "".join(p[0] for p in partes[:2]).upper()

    def clean(self):
        # Normalizamos y validamos los textos obligatorios.
        self.nombre = (self.nombre or "").strip()
        if not self.nombre:
            raise ValidationError({"nombre": "El nombre es obligatorio."})
        if len(self.nombre) < 3:
            raise ValidationError({"nombre": "El nombre debe tener al menos 3 caracteres."})
        self.email = (self.email or "").strip().lower()
