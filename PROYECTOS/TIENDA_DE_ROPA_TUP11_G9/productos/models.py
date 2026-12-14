from django.db import models
from django.core.exceptions import ValidationError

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

    def clean(self):
       if self.precio is not None and self.precio <=0:
          raise ValidationError({"precio": "El precio debe ser mayor que cero."})
          
    
    def __str__(self):
      return f"{self.nombre} - talle {self.talle}"