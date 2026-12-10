import uuid
from datetime import date
from decimal import Decimal
from django.core.exceptions import ValidationError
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
    def entrega_estimada_texto(self):
        """Formatea YYYY-MM-DD como dd/mm/yyyy; si es texto previo, lo devuelve sin cambios."""
        try:
            return date.fromisoformat(self.entrega_estimada).strftime('%d/%m/%Y')
        except (TypeError, ValueError):
            return self.entrega_estimada

    @property
    def ultimo_certificado(self):
        """Devuelve la fecha del certificado más reciente entre sus unidades (o None si aún no hay)."""
        fechas = [u.ultimo_certificado for u in self.unidades.all() if u.ultimo_certificado]
        return max(fechas) if fechas else None

    @property
    def es_archivado(self):
        return self.estado == self.ESTADO_ARCHIVADO

    @property
    def avance_total(self):
        """Calcula el avance global del edificio como promedio del avance de sus unidades."""
        unidades = list(self.unidades.all())
        if not unidades:
            return 0.0
        return round(sum(u.avance_obra for u in unidades) / len(unidades), 1)

    @property
    def todas_unidades_terminadas(self):
        unidades = list(self.unidades.all())
        return bool(unidades) and all(u.avance_obra >= 100.0 for u in unidades)

    def actualizar_estado_automatico(self):
        """Pasa el edificio a Finalizado automáticamente cuando todas sus unidades llegan al 100%."""
        if self.estado == self.ESTADO_EN_CONSTRUCCION and self.todas_unidades_terminadas:
            self.estado = self.ESTADO_FINALIZADO
            self.save(update_fields=['estado'])

    def archivar(self):
        if self.estado != self.ESTADO_FINALIZADO:
            raise ValidationError('Solo un edificio Finalizado puede pasar a estado Archivado.')
        self.estado = self.ESTADO_ARCHIVADO
        self.save(update_fields=['estado'])

    def restaurar(self):
        if self.estado != self.ESTADO_ARCHIVADO:
            raise ValidationError('Solo un edificio Archivado puede ser restaurado.')
        self.estado = self.ESTADO_FINALIZADO
        self.save(update_fields=['estado'])


class Unidad(models.Model):
    """
    Representa un departamento (unidad funcional) dentro de un Edificio.
    Para evitar redundancia, solo almacena `piso` y `depto`; el identificador
    comercial y el código UF se calculan dinámicamente con @property.
    """
    PESO_OBRA_GRIS = 40
    PESO_INSTALACIONES = 25
    PESO_INTERIOR = 20
    PESO_TERMINACIONES = 15

    token_acceso = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    edificio = models.ForeignKey(Edificio, on_delete=models.CASCADE, related_name='unidades')
    comprador = models.ForeignKey(
        'usuarios.Comprador',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='unidades',
    )

    piso = models.PositiveIntegerField('Piso')
    depto = models.CharField('Depto', max_length=20)
    tipologia = models.CharField('Tipología', max_length=180, blank=True, default='')
    superficie_cubierta = models.PositiveIntegerField('Sup. cubierta (m²)')
    superficie_balcon = models.PositiveIntegerField('Sup. balcón (m²)', blank=True, null=True)
    plano_imagen = models.ImageField('Plano del departamento', upload_to='planos/%Y/%m/', blank=True, null=True)

    precio_usd = models.PositiveIntegerField('Precio (USD)', validators=[MinValueValidator(1000)])
    anticipo_pct = models.PositiveIntegerField(
        'Anticipo (%)', blank=True, null=True, validators=[MinValueValidator(0), MaxValueValidator(90)]
    )
    cuotas_totales = models.PositiveIntegerField(
        'Cuotas totales', blank=True, null=True, validators=[MinValueValidator(1)]
    )
    fecha_inicio_pagos = models.DateField('Fecha de inicio de pagos', blank=True, null=True)
    ultimo_certificado = models.DateField('Último certificado', blank=True, null=True)

    av_obra_gris = models.PositiveIntegerField('Obra gris (%)', default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    av_instalaciones = models.PositiveIntegerField('Instalaciones (%)', default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    av_interior = models.PositiveIntegerField('Interior (%)', default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])
    av_terminaciones = models.PositiveIntegerField('Terminaciones (%)', default=0, validators=[MinValueValidator(0), MaxValueValidator(100)])

    class Meta:
        ordering = ['edificio__nombre', 'piso', 'depto']
        unique_together = ('edificio', 'piso', 'depto')
        verbose_name = 'Unidad'
        verbose_name_plural = 'Unidades'

    def __str__(self):
        return f'{self.edificio.nombre} · {self.identificador}'

    def clean(self):
        if self.edificio_id and self.edificio.es_archivado:
            raise ValidationError('No se pueden crear ni modificar unidades de un edificio Archivado.')

    @property
    def identificador(self):
        return f'Piso {self.piso} · Depto {self.depto.upper()}'

    @property
    def codigo(self):
        return f'UF-{self.piso}{self.depto.upper()}'

    @property
    def superficie_texto(self):
        if self.superficie_balcon:
            return f'{self.superficie_cubierta} m² + {self.superficie_balcon} m² balcón'
        return f'{self.superficie_cubierta} m²'

    @property
    def tiene_contrato(self):
        return self.comprador_id is not None

    @property
    def monto_anticipo_usd(self):
        if self.anticipo_pct is None:
            return 0.0
        return round(self.precio_usd * (self.anticipo_pct / 100.0), 2)

    @property
    def valor_cuota_usd(self):
        if not self.cuotas_totales or self.cuotas_totales <= 0:
            return 0.0
        return round((self.precio_usd - self.monto_anticipo_usd) / self.cuotas_totales, 2)

    @property
    def avance_obra(self):
        """Calcula el avance ponderado de la unidad según los 4 rubros."""
        return round(
            (
                self.PESO_OBRA_GRIS * self.av_obra_gris
                + self.PESO_INSTALACIONES * self.av_instalaciones
                + self.PESO_INTERIOR * self.av_interior
                + self.PESO_TERMINACIONES * self.av_terminaciones
            ) / 100.0,
            1,
        )

    @property
    def cuotas_pagadas(self):
        return self.pagos.count()

    @property
    def monto_pagado_usd(self):
        if not self.tiene_contrato:
            return 0.0
        return round(self.monto_anticipo_usd + self.valor_cuota_usd * self.cuotas_pagadas, 2)

    @property
    def saldo_pendiente_usd(self):
        return round(max(0.0, self.precio_usd - self.monto_pagado_usd), 2)

    @property
    def porcentaje_pagado(self):
        if not self.tiene_contrato or self.precio_usd <= 0:
            return 0.0
        return round((self.monto_pagado_usd / self.precio_usd) * 100.0, 1)


class Pago(models.Model):
    """
    Registro de pago de una cuota mensual de una Unidad con su comprobante real.
    """
    unidad = models.ForeignKey(Unidad, on_delete=models.PROTECT, related_name='pagos')
    numero_cuota = models.PositiveIntegerField('N.º de cuota')
    fecha_pago = models.DateField('Fecha de pago')
    monto_usd = models.DecimalField('Monto (USD)', max_digits=12, decimal_places=2, default=Decimal('0.00'))
    comprobante = models.FileField('Comprobante (PDF o imagen)', upload_to='comprobantes/%Y/%m/')

    class Meta:
        ordering = ['numero_cuota']
        unique_together = ('unidad', 'numero_cuota')
        verbose_name = 'Pago'
        verbose_name_plural = 'Pagos'

    def __str__(self):
        return f'Cuota #{self.numero_cuota} · {self.unidad}'

    def clean(self):
        if not self.unidad_id:
            return
        if self.unidad.edificio.es_archivado:
            raise ValidationError('No se pueden registrar pagos en un edificio Archivado.')
        if not self.unidad.tiene_contrato:
            raise ValidationError('La unidad debe tener un comprador adjudicado.')
        if not self.unidad.cuotas_totales or self.numero_cuota > self.unidad.cuotas_totales:
            raise ValidationError('El número de cuota supera las cuotas totales del plan.')