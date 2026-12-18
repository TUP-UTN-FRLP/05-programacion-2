from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class Pedido(models.Model):

    class Estado(models.TextChoices):
        PENDIENTE = 'pendiente', 'Pendiente'
        EN_PREPARACION = 'en_preparacion', 'En preparación'
        LISTO = 'listo', 'Listo'
        ENTREGADO = 'entregado', 'Entregado'

    mesa = models.ForeignKey(
        'mesas.Mesa',
        on_delete=models.PROTECT,
        related_name='pedidos',
    )
    plato = models.ForeignKey(
        'platos.Plato',
        on_delete=models.PROTECT,
        related_name='pedidos',
    )
    cantidad = models.PositiveIntegerField(
        'cantidad',
        validators=[MinValueValidator(1, message='La cantidad debe ser mayor que 0.')],
    )
    estado = models.CharField(
        'estado',
        max_length=20,
        choices=Estado.choices,
        default=Estado.PENDIENTE,
    )
    creado = models.DateTimeField('creado', auto_now_add=True)
    ocupada_desde = models.DateTimeField(null=True, blank=True, editable=False)
    precio_unitario = models.DecimalField(
        'precio unitario aplicado', max_digits=14, decimal_places=2, null=True, blank=True,
    )
    indicaciones = models.TextField(blank=True)
    extras = models.TextField(blank=True)
    alergia_informada = models.CharField(max_length=500, blank=True)
    envio_id = models.UUIDField(unique=True, null=True, editable=False)

    class Meta:
        verbose_name = 'pedido'
        verbose_name_plural = 'pedidos'
        ordering = ['-creado']

    def __str__(self):
        return f'{self.cantidad} x {self.plato} · {self.mesa}'

    def siguiente_estado(self):
        orden = self.Estado.values
        posicion = orden.index(self.estado)

        if posicion == len(orden) - 1:
            raise ValidationError('El pedido ya fue entregado.')

        return orden[posicion + 1]

    def etiqueta_siguiente_estado(self):
        try:
            return self.Estado(self.siguiente_estado()).label
        except ValidationError:
            return ''

    @property
    def es_de_la_ocupacion_actual(self):
        return self.ocupada_desde is not None and self.ocupada_desde == self.mesa.ocupada_desde

    @property
    def clave_visita(self):
        # Los pedidos históricos sin hora de ocupación conservan tarjetas individuales.
        return self.mesa_id, self.ocupada_desde if self.ocupada_desde is not None else self.pk

    @property
    def subtotal(self):
        if self.precio_unitario is not None:
            return self.precio_unitario * self.cantidad
        return None
