from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from mesas.plano import PLANO_ALTO, PLANO_ANCHO, acomodar, estado_de


class Mesa(models.Model):
    FORMAS = [
        ('redonda', 'Redonda'),
        ('cuadrada', 'Cuadrada'),
        ('larga', 'Larga'),
    ]
    # Ancho y alto de cada forma en el plano.
    MEDIDAS = {
        'redonda': (76, 76),
        'cuadrada': (84, 84),
        'larga': (168, 76),
    }
    # Sillas con las que aparece una mesa nueva agregada desde Armar salón.
    SILLAS_INICIALES = {'redonda': 2, 'cuadrada': 4, 'larga': 6}
    MAX_SILLAS_EXTRA = 2

    numero = models.PositiveIntegerField(
        'número',
        unique=True,
        validators=[
            MinValueValidator(1, message='El número de mesa debe ser mayor que 0.'),
        ],
        error_messages={'unique': 'Ya existe una mesa con ese número.'},
    )
    capacidad = models.PositiveIntegerField(
        'capacidad',
        validators=[
            MinValueValidator(1, message='La capacidad debe estar entre 1 y 20 personas.'),
            MaxValueValidator(20, message='La capacidad debe estar entre 1 y 20 personas.'),
        ],
    )
    abierta = models.BooleanField('abierta', default=True)
    forma = models.CharField('forma', max_length=10, choices=FORMAS, default='cuadrada')
    # Vacías = la mesa existe pero no tiene lugar en el plano (plano lleno).
    pos_x = models.PositiveIntegerField(
        'posición horizontal',
        null=True,
        blank=True,
        validators=[MaxValueValidator(PLANO_ANCHO, message='La mesa se sale del plano.')],
    )
    pos_y = models.PositiveIntegerField(
        'posición vertical',
        null=True,
        blank=True,
        validators=[MaxValueValidator(PLANO_ALTO, message='La mesa se sale del plano.')],
    )
    personas = models.PositiveIntegerField('personas sentadas', default=0)
    sillas_extra = models.PositiveIntegerField(
        'sillas extra',
        default=0,
        validators=[
            MaxValueValidator(MAX_SILLAS_EXTRA, message='Se pueden agregar hasta 2 sillas extra.'),
        ],
    )
    # Cuándo se sentó el grupo actual. Vacío si la mesa está libre.
    # Pedidos lo usa para armar la cuenta de cada grupo sin mezclarla con el anterior.
    ocupada_desde = models.DateTimeField('ocupada desde', null=True, blank=True)

    class Meta:
        verbose_name = 'mesa'
        verbose_name_plural = 'mesas'
        ordering = ['numero']

    def __str__(self):
        return f'Mesa {self.numero}'

    @property
    def ancho(self):
        return self.MEDIDAS.get(self.forma, self.MEDIDAS['cuadrada'])[0]

    @property
    def alto(self):
        return self.MEDIDAS.get(self.forma, self.MEDIDAS['cuadrada'])[1]

    @property
    def ocupada(self):
        return self.personas > 0

    @property
    def lugares(self):
        return self.capacidad + self.sillas_extra

    @property
    def estado(self):
        """'libre', 'ocupada' o 'cerrada': la misma regla que usa el plano."""
        return estado_de(self)

    @property
    def en_plano(self):
        return self.pos_x is not None and self.pos_y is not None

    def ocupados_en_plano(self):
        """Rectángulos de las otras mesas y de los elementos que ya están en el plano."""
        ocupados = [
            (m.pos_x, m.pos_y, m.ancho, m.alto)
            for m in Mesa.objects.exclude(pk=self.pk).exclude(pos_x=None).exclude(pos_y=None)
        ]
        ocupados += [(e.pos_x, e.pos_y, e.ancho, e.alto) for e in ElementoPlano.objects.all()]
        return ocupados

    def lugar_libre(self, forma=None):
        """Dónde quedaría la mesa (con esta forma o con otra) sin tapar a nadie.

        Si ya está en un lugar libre, lo conserva. Devuelve (x, y) o None si no hay lugar.
        """
        ancho, alto = self.MEDIDAS.get(forma or self.forma, self.MEDIDAS['cuadrada'])
        return acomodar(self.pos_x, self.pos_y, ancho, alto, self.ocupados_en_plano())

    def save(self, *args, **kwargs):
        # Una mesa nueva sin posición aparece en el primer lugar libre del plano.
        # Si el plano está lleno se guarda igual, sin lugar, y se ve en la lista
        # "Sin lugar en el plano" para ubicarla después.
        if self._state.adding and not self.en_plano:
            lugar = self.lugar_libre()
            self.pos_x, self.pos_y = lugar if lugar else (None, None)
        super().save(*args, **kwargs)

    def clean(self):
        # Solo se comparan valores que ya son números: si un campo es inválido,
        # Django ya marcó su error y no hay que comparar texto con números.
        errores = {}
        if isinstance(self.pos_x, int) and self.pos_x + self.ancho > PLANO_ANCHO:
            errores['pos_x'] = 'La mesa se sale del plano.'
        if isinstance(self.pos_y, int) and self.pos_y + self.alto > PLANO_ALTO:
            errores['pos_y'] = 'La mesa se sale del plano.'
        if self.abierta is False and isinstance(self.personas, int) and self.personas > 0:
            errores['abierta'] = 'No se puede cerrar una mesa con clientes. Primero liberala.'
        if (
            isinstance(self.capacidad, int) and self.capacidad >= 1
            and isinstance(self.sillas_extra, int)
            and isinstance(self.personas, int)
            and self.personas > self.capacidad + self.sillas_extra
        ):
            minimo = self.personas - self.sillas_extra
            extra = f' y {self.sillas_extra} silla(s) extra' if self.sillas_extra else ''
            errores['capacidad'] = (
                f'Hay {self.personas} personas sentadas{extra}: la capacidad no puede ser '
                f'menor que {minimo}. Liberá la mesa antes de achicarla.'
            )
        if errores:
            raise ValidationError(errores)


class ElementoPlano(models.Model):
    TIPOS = [
        ('entrada', 'Entrada'),
        ('barra', 'Barra'),
        ('cocina', 'Cocina'),
        ('banos', 'Baños'),
        ('ventanal', 'Ventanal'),
        ('columna', 'Columna'),
    ]
    # Ancho y alto con que aparece cada tipo al agregarlo.
    MEDIDAS_INICIALES = {
        'entrada': (120, 24),
        'barra': (96, 260),
        'cocina': (160, 100),
        'banos': (96, 72),
        'ventanal': (300, 22),
        'columna': (32, 32),
    }

    tipo = models.CharField('tipo', max_length=10, choices=TIPOS)
    pos_x = models.PositiveIntegerField(
        'posición horizontal',
        default=0,
        validators=[MaxValueValidator(PLANO_ANCHO, message='El elemento se sale del plano.')],
    )
    pos_y = models.PositiveIntegerField(
        'posición vertical',
        default=0,
        validators=[MaxValueValidator(PLANO_ALTO, message='El elemento se sale del plano.')],
    )
    ancho = models.PositiveIntegerField(
        'ancho',
        validators=[
            MinValueValidator(20, message='El ancho mínimo es 20.'),
            MaxValueValidator(PLANO_ANCHO, message='El elemento es más ancho que el plano.'),
        ],
    )
    alto = models.PositiveIntegerField(
        'alto',
        validators=[
            MinValueValidator(20, message='El alto mínimo es 20.'),
            MaxValueValidator(PLANO_ALTO, message='El elemento es más alto que el plano.'),
        ],
    )

    class Meta:
        verbose_name = 'elemento del plano'
        verbose_name_plural = 'elementos del plano'
        ordering = ['id']

    def __str__(self):
        return self.get_tipo_display()

    @property
    def vertical(self):
        return self.alto > self.ancho * 1.6

    def clean(self):
        errores = {}
        if isinstance(self.pos_x, int) and isinstance(self.ancho, int) and self.pos_x + self.ancho > PLANO_ANCHO:
            errores['pos_x'] = 'El elemento se sale del plano.'
        if isinstance(self.pos_y, int) and isinstance(self.alto, int) and self.pos_y + self.alto > PLANO_ALTO:
            errores['pos_y'] = 'El elemento se sale del plano.'
        if errores:
            raise ValidationError(errores)
