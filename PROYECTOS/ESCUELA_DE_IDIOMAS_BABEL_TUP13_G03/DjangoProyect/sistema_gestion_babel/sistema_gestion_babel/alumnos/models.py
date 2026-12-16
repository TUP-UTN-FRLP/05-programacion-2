from django.core.exceptions import ValidationError
from django.db import models
from datetime import date
from dateutil.relativedelta import relativedelta

from .validaciones import (
    validar_apellido,
    validar_dni,
    validar_nombre,
    validar_telefono,
)


class Alumno(models.Model):
    id_alumno = models.AutoField(primary_key=True)

    nombre = models.CharField(max_length=30)
    apellido = models.CharField(max_length=30)

    dni = models.CharField(
        max_length=12,
        validators=[validar_dni],
    )
    telefono = models.CharField(
        max_length=20,
        validators=[validar_telefono],
    )

    fecha_nacimiento = models.DateField()
    estado = models.BooleanField(default=True)

    class Meta:
        verbose_name = "alumno"
        verbose_name_plural = "alumnos"
        ordering = ["apellido", "nombre"]

    def __str__(self):
        return f"{self.apellido}, {self.nombre}"

    def clean(self):
        errores = {}
        hoy = date.today()
        limite_max = hoy - relativedelta(years=120)
        limite_min = hoy - relativedelta(years=18)
        # Limita la edad a un rango válido de 18 a 120 años.
        if not self.fecha_nacimiento:
            errores["fecha_nacimiento"] = "La fecha de nacimiento es obligatoria." # noqa
        elif not isinstance(self.fecha_nacimiento, date):
            errores["fecha_nacimiento"] = "La fecha de nacimiento no es válida." # noqa
        else:
            if self.fecha_nacimiento < limite_max:
                errores["fecha_nacimiento"] = "La fecha de nacimiento no es válida." # noqa
            elif self.fecha_nacimiento > limite_min:
                errores["fecha_nacimiento"] = "Debes tener al menos 18 años."

        #  Nombre: obligatorio + validar + normalizar
        if not (self.nombre or "").strip():
            errores["nombre"] = "El nombre es obligatorio."
        else:
            try:
                # validar_nombre devuelve el valor normalizado (Title Case)
                self.nombre = validar_nombre(self.nombre)
            except ValidationError as exc:
                errores["nombre"] = exc.messages

        #  Apellido: obligatorio + validar + normalizar
        if not (self.apellido or "").strip():
            errores["apellido"] = "El apellido es obligatorio."
        else:
            try:
                self.apellido = validar_apellido(self.apellido)
            except ValidationError as exc:
                errores["apellido"] = exc.messages

        if isinstance(self.dni, str):
            self.dni = self.dni.strip()
        if isinstance(self.telefono, str):
            self.telefono = self.telefono.strip()

        if errores:
            raise ValidationError(errores)

        super().clean()
