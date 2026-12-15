from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models

from .validaciones import (
    validar_apellido,
    validar_dni,
    validar_horario,
    validar_idioma,
    validar_legajo,
    validar_nivel,
    validar_nombre,
    validar_nombre_curso,
    validar_telefono,
)


class Curso(models.Model):
    id_curso = models.SmallAutoField(primary_key=True)
    profesor = models.OneToOneField(
        "Profesores",
        on_delete=models.SET_NULL,
        db_column='id_profesor',
        null=True,
        blank=True,
        related_name='curso',
    )
    idioma = models.CharField(max_length=150)
    nivel = models.CharField(max_length=50)
    cupo = models.PositiveSmallIntegerField()
    horario = models.CharField(max_length=50, default='')
    descripcion = models.CharField(max_length=255)
    nombre = models.CharField(max_length=150)
    cuota_mensual = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        verbose_name = "curso"
        verbose_name_plural = "cursos"

    def __str__(self):
        return f"{self.nombre} ({self.idioma} - {self.nivel})"

    def clean(self):
        errores = {}

        # Nombre: obligatorio + validar + normalizar
        if not (self.nombre or "").strip():
            errores["nombre"] = "El nombre del curso es obligatorio."
        else:
            try:
                self.nombre = validar_nombre_curso(self.nombre)
            except ValidationError as exc:
                errores["nombre"] = exc.messages

        # Idioma
        if not (self.idioma or "").strip():
            errores["idioma"] = "El idioma es obligatorio."
        else:
            try:
                self.idioma = validar_idioma(self.idioma)
            except ValidationError as exc:
                errores["idioma"] = exc.messages

        # Nivel
        if not (self.nivel or "").strip():
            errores["nivel"] = "El nivel es obligatorio."
        else:
            try:
                self.nivel = validar_nivel(self.nivel)
            except ValidationError as exc:
                errores["nivel"] = exc.messages

        # Cupo
        if self.cupo is None:
            errores["cupo"] = "El cupo es obligatorio."
        elif self.cupo <= 0:
            errores["cupo"] = "El cupo debe ser mayor a 0."
        elif self.cupo > 100:
            errores["cupo"] = "El cupo no puede superar los 100 alumnos."

        # Descripción
        if not (self.descripcion or "").strip():
            errores["descripcion"] = "La descripción es obligatoria."
        elif len(self.descripcion.strip()) < 10:
            errores["descripcion"] = "La descripción debe tener al menos 10 caracteres." # noqa
        elif len(self.descripcion) > 255:
            errores["descripcion"] = "La descripción no puede superar los 255 caracteres." # noqa

        # Cuota mensual
        if self.cuota_mensual is None:
            errores["cuota_mensual"] = "La cuota mensual es obligatoria."
        elif self.cuota_mensual <= Decimal("0"):
            errores["cuota_mensual"] = "La cuota mensual debe ser mayor a 0."
        elif self.cuota_mensual > Decimal("99999999.99"):
            errores["cuota_mensual"] = "La cuota mensual es demasiado alta."

        if not (self.horario or "").strip():
            errores["horario"] = "El horario es obligatorio."
        else:
            try:
                self.horario = validar_horario(self.horario)
            except ValidationError as exc:
                errores["horario"] = exc.messages

        if errores:
            raise ValidationError(errores)

        super().clean()


class Profesores(models.Model):
    id_profesor = models.SmallAutoField(primary_key=True)
    legajo = models.CharField(max_length=8)
    DNI = models.CharField(max_length=12)
    nombre = models.CharField(max_length=150)
    apellido = models.CharField(max_length=150)
    telefono = models.CharField(max_length=20)
    mail = models.EmailField(max_length=255)
    direccion = models.CharField(max_length=255)

    class Meta:
        verbose_name = "profesor"
        verbose_name_plural = "profesores"

    def __str__(self):
        return f"{self.nombre} {self.apellido}"

    def clean(self):
        errores = {}

        # Legajo
        if not (self.legajo or "").strip():
            errores["legajo"] = "El legajo es obligatorio."
        else:
            try:
                self.legajo = validar_legajo(self.legajo)
            except ValidationError as exc:
                errores["legajo"] = exc.messages

        # DNI
        if not (self.DNI or "").strip():
            errores["DNI"] = "El DNI es obligatorio."
        else:
            try:
                self.DNI = validar_dni(self.DNI)
            except ValidationError as exc:
                errores["DNI"] = exc.messages

        # Nombre
        if not (self.nombre or "").strip():
            errores["nombre"] = "El nombre es obligatorio."
        else:
            try:
                self.nombre = validar_nombre(self.nombre)
            except ValidationError as exc:
                errores["nombre"] = exc.messages

        # Apellido
        if not (self.apellido or "").strip():
            errores["apellido"] = "El apellido es obligatorio."
        else:
            try:
                self.apellido = validar_apellido(self.apellido)
            except ValidationError as exc:
                errores["apellido"] = exc.messages

        # Teléfono
        if not (self.telefono or "").strip():
            errores["telefono"] = "El teléfono es obligatorio."
        else:
            try:
                self.telefono = validar_telefono(self.telefono)
            except ValidationError as exc:
                errores["telefono"] = exc.messages

        # Mail: EmailField ya valida formato, acá normalizamos
        if not (self.mail or "").strip():
            errores["mail"] = "El correo electrónico es obligatorio."
        else:
            self.mail = self.mail.strip().lower()

        # Dirección
        if not (self.direccion or "").strip():
            errores["direccion"] = "La dirección es obligatoria."
        elif len(self.direccion.strip()) < 5:
            errores["direccion"] = "La dirección debe tener al menos 5 caracteres." # noqa
        elif len(self.direccion) > 255:
            errores["direccion"] = "La dirección no puede superar los 255 caracteres." # noqa

        if errores:
            raise ValidationError(errores)

        super().clean()
