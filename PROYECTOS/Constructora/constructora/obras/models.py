import uuid
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Edificio(models.Model):
    """
    Representa un emprendimiento/edificio de la constructora.
    No pide fecha de último certificado al crearse porque los certificados
    se emiten a nivel de cada unidad.
    """
    ESTADO_EN_CONSTRUCCION = 'En construcción'
    ESTADO_FINALIZADO = 'Finalizado'
    ESTADO_ARCHIVADO = 'Archivado'

    ESTADOS = [
        (ESTADO_EN_CONSTRUCCION, 'En construcción'),
        (ESTADO_FINALIZADO, 'Finalizado'),
        (ESTADO_ARCHIVADO, 'Archivado'),
    ]

    nombre = models.CharField('Nombre del edificio', max_length=150)
    ubicacion = models.CharField('Ubicación', max_length=180, blank=True, default='')
    entrega_estimada = models.CharField('Entrega estimada', max_length=80)
    estado = models.CharField('Estado', max_length=40, choices=ESTADOS, default=ESTADO_EN_CONSTRUCCION)

    class Meta:
        ordering = ['nombre']
        verbose_name = 'Edificio'
        verbose_name_plural = 'Edificios'

    def __str__(self):
        return self.nombre

    @property
    def ultimo_certificado(self):
        """Devuelve la fecha del certificado más reciente entre sus unidades (o None si aún no hay)."""
        fechas = [u.ultimo_certificado for u in self.unidades.all() if u.ultimo_certificado]
        return max(fechas) if fechas else None


class Unidad(models.Model):
    """
    Representa un departamento (unidad funcional) dentro de un Edificio.
    Para evitar redundancia, solo almacena `piso` y `depto`; el identificador
    comercial y el código UF se calculan dinámicamente con @property.
    """
    # Token único no predecible (UUID) para el enlace del comprador en el portal (Iteración 4).
    token_acceso = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    # Relación 1:N -> Un edificio tiene muchas unidades.
    edificio = models.ForeignKey(Edificio, on_delete=models.CASCADE, related_name='unidades')

    # Relación 1:N -> Comprador adjudicado (null=True porque una unidad en pozo puede estar disponible)
    # SET_NULL asegura que si se borra un comprador sin movimientos no se pierda el departamento.
    comprador = models.ForeignKey(
        'usuarios.Comprador',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='unidades',
    )

    # Ubicación dentro del edificio (única por edificio: no puede haber dos 4°B en la misma torre)
    piso = models.PositiveIntegerField('Piso')
    depto = models.CharField('Depto', max_length=20)
    tipologia = models.CharField('Tipología', max_length=180, blank=True, default='')
    superficie_cubierta = models.PositiveIntegerField('Sup. cubierta (m²)')
    superficie_balcon = models.PositiveIntegerField('Sup. balcón (m²)', blank=True, null=True)

    # Imagen real del plano del departamento (usa Pillow y se guarda en media/planos/YYYY/MM/)
    plano_imagen = models.ImageField('Plano del departamento', upload_to='planos/%Y/%m/', blank=True, null=True)

    # Condiciones financieras base del plan de cuotas en USD (sin valores precargados)
    precio_usd = models.PositiveIntegerField('Precio (USD)', validators=[MinValueValidator(1000)])
    anticipo_pct = models.PositiveIntegerField('Anticipo (%)', validators=[MinValueValidator(0), MaxValueValidator(90)])
    cuotas_totales = models.PositiveIntegerField('Cuotas totales', validators=[MinValueValidator(1)])
    fecha_inicio_pagos = models.DateField('Fecha de inicio de pagos', blank=True, null=True)

    # Fecha de última medición física de esta unidad (se completa al certificar avances en Iteración 3)
    ultimo_certificado = models.DateField('Último certificado', blank=True, null=True)

    class Meta:
        ordering = ['edificio__nombre', 'piso', 'depto']
        unique_together = ('edificio', 'piso', 'depto')
        verbose_name = 'Unidad'
        verbose_name_plural = 'Unidades'

    def __str__(self):
        return f'{self.edificio.nombre} · {self.identificador}'

    @property
    def identificador(self):
        """Genera el rótulo legible sin duplicar columnas en la base de datos."""
        return f'Piso {self.piso} · Depto {self.depto.upper()}'

    @property
    def codigo(self):
        """Genera el código corto UF automáticamente a partir del piso y departamento."""
        return f'UF-{self.piso}{self.depto.upper()}'

    @property
    def superficie_texto(self):
        """Devuelve la superficie formateada lista para mostrar en plantillas."""
        if self.superficie_balcon:
            return f'{self.superficie_cubierta} m² + {self.superficie_balcon} m² balcón'
        return f'{self.superficie_cubierta} m²'

    @property
    def tiene_contrato(self):
        """Indica si la unidad ya fue adjudicada a un comprador."""
        return self.comprador_id is not None

    @property
    def monto_anticipo_usd(self):
        """Calcula el monto en USD correspondiente al anticipo inicial."""
        return round(self.precio_usd * (self.anticipo_pct / 100.0), 2)

    @property
    def valor_cuota_usd(self):
        """Calcula el valor fijo en USD de cada cuota del saldo financiado."""
        if self.cuotas_totales <= 0:
            return 0.0
        return round((self.precio_usd - self.monto_anticipo_usd) / self.cuotas_totales, 2)
