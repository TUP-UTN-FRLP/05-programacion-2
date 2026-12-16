
from django.db import models
from django.core.exceptions import ValidationError


def validar_cuit(cuit):
    # Verificar que tenga exactamente 11 dígitos
    if not cuit.isdigit() or len(cuit) != 11:
        raise ValidationError(
            "El CUIT debe contener exactamente 11 dígitos."
        )

    # Multiplicadores para calcular el dígito verificador
    multiplicadores = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]

    suma = sum(
        int(digito) * multiplicador
        for digito, multiplicador in zip(
            cuit[:10], multiplicadores
        )
    )

    resto = suma % 11
    verificador = 11 - resto

    if verificador == 11:
        verificador = 0
    elif verificador == 10:
        verificador = 9

    # Comparar el dígito calculado con el ingresado
    if int(cuit[10]) != verificador:
        raise ValidationError(
            "El CUIT ingresado no es válido."
        )


class Proveedor(models.Model):

    razon_social = models.CharField(max_length=150)

    nombre_fantasia = models.CharField(
        max_length=150,
        blank=True
    )

    cuit = models.CharField(
        max_length=11,
        unique=True,
        validators=[validar_cuit]
    )

    telefono = models.CharField(
        max_length=30,
        blank=True
    )

    email = models.EmailField(blank=True)

    direccion = models.TextField(blank=True)

    activo = models.BooleanField(default=True)

    def __str__(self):
        if self.nombre_fantasia:
            return self.nombre_fantasia

        return self.razon_social
