from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
from .validators import normalizar_nombre


class Especie(models.Model):
    nombre = models.CharField(max_length=50, unique=True)

    class Meta:
        verbose_name = 'especie'
        verbose_name_plural = 'especies'
        ordering = ['nombre']

    def clean(self):
        # El unique=True de la base distingue mayúsculas ("Canino" y "canino" pasan),
        # así que acá se compara sin importar mayúsculas ni espacios de más.
        self.nombre = ' '.join((self.nombre or '').split())
        if not self.nombre:
            raise ValidationError({'nombre': self._meta.get_field('nombre').error_messages['blank']})
        repetida = Especie.objects.filter(nombre__iexact=self.nombre).exclude(pk=self.pk)
        if repetida.exists():
            raise ValidationError({'nombre': 'Ya existe una especie con ese nombre.'})

    def save(self, *args, **kwargs):
        self.nombre = normalizar_nombre(self.nombre)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.nombre


class Raza(models.Model):
    # Cada especie tiene una raza "Mestizo".
    especie = models.ForeignKey(
        Especie,
        on_delete=models.PROTECT,
        related_name='razas',
    )
    nombre = models.CharField(max_length=50)

    class Meta:
        verbose_name = 'raza'
        verbose_name_plural = 'razas'
        ordering = ['especie__nombre', 'nombre']
        constraints = [
            models.UniqueConstraint(
                fields=['especie', 'nombre'],
                name='raza_unica_por_especie',
            ),
        ]

    def clean(self):
        # La restricción de la base distingue mayúsculas ("Shar Pei" y "Shar pei" pasan),
        # así que acá se compara dentro de la misma especie sin importar mayúsculas ni espacios.
        self.nombre = ' '.join((self.nombre or '').split())
        if not self.nombre:
            raise ValidationError({'nombre': self._meta.get_field('nombre').error_messages['blank']})
        if self.especie_id is None:
            return  # sin especie no hay con qué comparar; ya lo marca el campo especie
        repetida = Raza.objects.filter(especie_id=self.especie_id, nombre__iexact=self.nombre).exclude(pk=self.pk)
        if repetida.exists():
            raise ValidationError({'nombre': 'Ya existe una raza con ese nombre para esa especie.'})

    def save(self, *args, **kwargs):
        self.nombre = normalizar_nombre(self.nombre)
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.especie} - {self.nombre}'


class Mascota(models.Model):

    class Sexo(models.TextChoices):
        MACHO = 'M', 'Macho'
        HEMBRA = 'H', 'Hembra'

    raza = models.ForeignKey(
        Raza,
        on_delete=models.PROTECT,
        related_name='mascotas',
    )
    nombre = models.CharField(max_length=50)
    sexo = models.CharField(max_length=1, choices=Sexo.choices)
    fecha_nacimiento = models.DateField(null=True, blank=True)
    peso = models.DecimalField(
        'peso (kg)',
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0.01)],
    )
    color = models.CharField(max_length=50, blank=True)
    # Unico pero opcional: null=True permite muchas mascotas sin microchip.
    microchip = models.CharField(max_length=20, unique=True, null=True, blank=True)
    castrado = models.BooleanField(default=False)
    activa = models.BooleanField(default=True)
    # Atajo para llegar a los duenios: mascota.duenios.all().
    # La tabla intermedia es MascotaDuenio, que guarda es_principal.
    duenios = models.ManyToManyField(
        'duenios.Duenio',
        through='MascotaDuenio',
        related_name='mascotas',
    )

    class Meta:
        verbose_name = 'mascota'
        verbose_name_plural = 'mascotas'
        ordering = ['nombre']

    def normalizar(self):
        # Saca espacios de más y deja todo en minúscula con la primera en mayúscula.
        self.nombre = ' '.join((self.nombre or '').split()).capitalize()

    def clean(self):
        self.normalizar()
        if self.fecha_nacimiento and self.fecha_nacimiento > timezone.localdate():
            raise ValidationError({'fecha_nacimiento': 'La fecha de nacimiento no puede ser futura.'})

    def save(self, *args, **kwargs):
        self.normalizar()
        # Un microchip vacio se guarda como NULL para no chocar con el UNIQUE.
        if not self.microchip:
            self.microchip = None
        super().save(*args, **kwargs)

    def mascotas_iguales_de(self, duenio):
        """Otras mascotas de ese dueño con los mismos datos que esta."""
        return Mascota.objects.filter(
            mascota_duenios__duenio=duenio,
            nombre__iexact=' '.join((self.nombre or '').split()),
            raza_id=self.raza_id,
            sexo=self.sexo,
            fecha_nacimiento=self.fecha_nacimiento,
            color__iexact=' '.join((self.color or '').split()),
            castrado=self.castrado,
        ).filter(activa=True).exclude(pk=self.pk)

    def __str__(self):
        return f'{self.nombre} ({self.raza})'


class MascotaDuenio(models.Model):
    """Une duenios y mascotas (N:M). Ser duenio es tener una fila aca."""

    mascota = models.ForeignKey(
        Mascota,
        on_delete=models.PROTECT,
        related_name='mascota_duenios',
    )
    duenio = models.ForeignKey(
        'duenios.Duenio',
        on_delete=models.PROTECT,
        related_name='mascota_duenios',
    )
    es_principal = models.BooleanField('responsable principal', default=False)

    class Meta:
        verbose_name = 'dueño de la mascota'
        verbose_name_plural = 'dueños de la mascota'
        constraints = [
            models.UniqueConstraint(
                fields=['mascota', 'duenio'],
                name='duenio_unico_por_mascota',
            ),
            # Como maximo un responsable principal por mascota.
            # Que haya al menos uno se controla en el admin.
            models.UniqueConstraint(
                fields=['mascota'],
                condition=models.Q(es_principal=True),
                name='un_principal_por_mascota',
            ),
        ]

    def __str__(self):
        principal = ' (principal)' if self.es_principal else ''
        return f'{self.duenio} - {self.mascota.nombre}{principal}'
