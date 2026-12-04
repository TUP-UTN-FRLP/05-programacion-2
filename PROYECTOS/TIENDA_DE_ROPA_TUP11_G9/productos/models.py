from django.db import models

class Producto(models.Model):
    TALLES = [
        ("S", "Small"),
        ("M", "Medium"),
        ("L", "Large"),
        ("XL", "Extra Large"),
    ]
    nombre = models.CharField(max_length=100)
    talle = models.CharField(max_length=3, choices=TALLES)
    precio = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)

    def __str__(self):
      return f"{self.nombre} - talle {self.talle}"