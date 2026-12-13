from datetime import date
from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
# Create your models here.

class Socio(models.Model):
    """
    Representa a un socio registrado en el gimnasio.
    """
    dni = models.CharField(
        max_length=10,
        unique=True,
        verbose_name="DNI"
    )

    nombre = models.CharField(max_length=50, verbose_name="Nombre")
    apellido = models.CharField(max_length=50, verbose_name="Apellido")
    email = models.EmailField(unique=True, verbose_name="Correo Electrónico")
    telefono = models.CharField(
        max_length=15,
        blank = True,
        null=True,
        verbose_name="Teléfono"
    )

    fecha_nacimiento = models.DateField(verbose_name="Fecha de Nacimiento")
    fecha_alta = models.DateField(
        auto_now_add=True, 
        default=timezone.now, 
        verbose_name="Fecha de Alta"
    )

    activo = models.BooleanField(default=True, verbose_name="Activo")

    class Meta:
        verbose_name = "Socio"
        verbose_name_plural = "Socios"
        ordering = ['apellido', 'nombre']

    def __str__(self):
        return f"{self.nombre} {self.apellido} (DNI: {self.dni})"

    @property
    def edad(self):
        """
        Calcula la edad del socio en años.
        """
        today = date.today()
        return today.year - self.fecha_nacimiento.year - (
            (today.month, today.day) < (self.fecha_nacimiento.month, self.fecha_nacimiento.day)
        )

    @property
    def es_dudor(self):
        """
        Devuelve True si el socio tiene al menos una cuota impaga y vencida
        """
        hoy = timezone.localdate()
        return self.cuotas.filter(pagada=False, fecha_vencimiento__lt=hoy).exists()

class Cuota(models.Model):
    """"
    Representa una cuota mensual asignada a un socio (Relacion 1:N)
    """
    socio = models.ForeignKey(
        Socio,
        on_delete=models.CASCADE, 
        related_name='cuotas',
        verbose_name="Socio"
    )

    periodo = models.CharField(
        max_length=7,
        verbose_name="Periodo (MM-YYYY)",
        help_text="Ejemplo: 12/2026"
    )

    monto = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
        verbose_name="Monto ($)"
    )

    fecha_vencimiento = models.DateField(verbose_name="Fecha de Vencimiento")
    pagada = models.BooleanField(default=False, verbose_name="Pagada")
    fecha_pago = models.DateField(
        null=True,
        blank=True,
        verbose_name="Fecha de Pago"
    )

    class Meta:
        verbose_name = "Cuota"
        verbose_name_plural = "Cuotas"
        ordering = ['-fecha_vencimiento']
        #Evitamos que se cargue 2 veces el mismo pediodo al mismo socio
        contraints = [
            models.UniqueConstraint(
                fields=['socio', 'periodo'],
                name='unique_cuota_por_socio_y_periodo'
            )
        ]

    def __str__(self):
        estado = "Pagada" if self.pagada else "Impaga"
        return f"{self.socio.apellido} - {self.periodo} (${self.monto})- [{estado}]"

    @property
    def esta_vencida(self):
        """
        Devuelve True si la cuota está vencida y no ha sido pagada.
        """
        return not self.pagada and timezone.localdate() > self.fecha_vencimiento

    def registrar_pago(self):
        """
        Marca la cuota como pagada con la fecha actual y guarda en la BD.
        """
        self.pagada = True
        self.fecha_pago = timezone.localdate()
        self.save()