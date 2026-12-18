from decimal import Decimal
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class Plato(models.Model):
    CATEGORIAS = [
        ('platos_frios', 'Platos fríos'),
        ('ensaladas', 'Ensaladas'),
        ('ensaladas_especiales', 'Ensaladas especiales'),
        ('platos_calientes', 'Platos calientes'),
        ('guarniciones', 'Guarniciones'),
        ('pastas', 'Pastas'),
        ('salsas', 'Salsas'),
        ('artesanales', 'Platos calientes artesanales'),
        ('parrilla', 'Parrilla'),
        ('sandwiches', 'Sándwiches'),
        ('sandwiches_frios', 'Sándwiches fríos'),
        ('sandwiches_calientes', 'Sándwiches calientes'),
        ('postres', 'Postres'),
        ('bebidas', 'Bebidas'),
    ]

    nombre = models.CharField('Nombre', max_length=120, unique=True)
    categoria = models.CharField('Categoría', max_length=30, choices=CATEGORIAS)
    descripcion = models.TextField('Descripción / Ingredientes', blank=True)
    acompanamiento_incluido = models.CharField('Acompañamiento incluido', max_length=120, blank=True)
    codigo_carta = models.SlugField(max_length=120, unique=True, null=True, blank=True, editable=False)
    precio = models.DecimalField(
        'Precio ($)',
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
        null=True,
        blank=True,
    )
    activo = models.BooleanField('Disponible', default=True)

    class Meta:
        verbose_name = 'plato'
        verbose_name_plural = 'platos'
        ordering = ['categoria', 'nombre']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(activo=False) | models.Q(precio__isnull=False),
                name='plato_activo_requiere_precio',
            ),
        ]

    def __str__(self):
        return self.nombre

    def clean(self):
        super().clean()
        if isinstance(self.nombre, str):
            self.nombre = self.nombre.strip()
        errores = {}
        if not isinstance(self.nombre, str) or not self.nombre:
            errores['nombre'] = 'El nombre del plato es obligatorio.'
        if self.activo and self.precio is None:
            errores['precio'] = 'Ingresá un precio antes de activar el plato.'
        if errores:
            raise ValidationError(errores)


class OpcionPlato(models.Model):
    class Tipo(models.TextChoices):
        VARIANTE = 'variante', 'Variante'
        GUARNICION = 'guarnicion', 'Guarnición'
        SALSA = 'salsa', 'Salsa'
        INGREDIENTE = 'ingrediente', 'Ingrediente que se puede quitar'
        EXTRA = 'extra', 'Extra'
        CAMBIO_VERDURA = 'cambio_verd', 'Cambio de verdura sin cargo'

    plato = models.ForeignKey(Plato, on_delete=models.CASCADE, related_name='opciones')
    tipo = models.CharField(max_length=12, choices=Tipo.choices)
    nombre = models.CharField(max_length=120)
    recargo = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal('0.00'))],
        help_text='Dejá vacío si está pendiente. Ingresá 0 si la opción está incluida.',
    )
    activa = models.BooleanField('Disponible', default=False)
    habitual = models.BooleanField('Variante habitual', default=False)

    class Meta:
        verbose_name = 'opción de plato'
        verbose_name_plural = 'opciones de plato'
        ordering = ['pk']
        constraints = [
            models.UniqueConstraint(fields=['plato', 'tipo', 'nombre'], name='opcion_unica_por_plato'),
            models.UniqueConstraint(fields=['plato'], condition=models.Q(habitual=True), name='variante_habitual_unica'),
            models.CheckConstraint(
                condition=models.Q(activa=False) | models.Q(recargo__isnull=False),
                name='opcion_activa_requiere_recargo',
            ),
            models.CheckConstraint(
                condition=models.Q(habitual=False) | models.Q(tipo='variante', recargo=0, recargo__isnull=False),
                name='opcion_habitual_es_variante_incluida',
            ),
        ]

    def __str__(self):
        return self.nombre

    def clean(self):
        super().clean()
        if self.habitual and (self.tipo != self.Tipo.VARIANTE or self.recargo != 0):
            raise ValidationError({'habitual': 'La preparación habitual debe ser una variante incluida.'})
        if self.activa and self.recargo is None:
            raise ValidationError({'recargo': 'Confirmá el recargo antes de activar la opción.'})
