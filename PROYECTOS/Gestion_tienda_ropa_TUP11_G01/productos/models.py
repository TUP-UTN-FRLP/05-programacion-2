from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
STOCK_BAJO_LIMITE = 5
# Significa que creamos una clase llamada Categoria que hereda de la clase Model de Django.
# La clase Model proporciona las funcionalidades necesarias para trabajar con la base de datos.
class Categoria(models.Model):
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField(blank=True)

    def __str__(self):
        return self.nombre

class Producto(models.Model):
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField(blank=True)
#Significa que estamos creando una relación entre Producto y Categoria.
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT
    )

    precio_compra = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    precio_venta = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    activo = models.BooleanField(default=True)

    def __str__(self):
        return self.nombre


class VarianteProducto(models.Model):
    
    producto = models.ForeignKey(
        Producto,
        on_delete=models.PROTECT
    )

    codigo = models.CharField(max_length=30, unique=True)
    talle = models.CharField(max_length=10)
    color = models.CharField(max_length=30)
    stock = models.PositiveIntegerField(default=0)
    archivada = models.BooleanField(default=False)
    def __str__(self):
        return f"{self.producto.nombre} - {self.talle} - {self.color}"

class MovimientoStock(models.Model):

    class Tipo(models.TextChoices):
        ENTRADA = "ENTRADA", "Entrada"
        SALIDA = "SALIDA", "Salida"
        AJUSTE = "AJUSTE", "Ajuste"

    variante = models.ForeignKey(
        VarianteProducto,
        on_delete=models.PROTECT,
        related_name="movimientos"
    )

    tipo = models.CharField(
        max_length=10,
        choices=Tipo.choices
    )

    cantidad = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )

    fecha = models.DateTimeField(auto_now_add=True)

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True
    )

    observacion = models.TextField(blank=True)

    def __str__(self):
        return f"{self.tipo} - {self.variante} - {self.cantidad}"        