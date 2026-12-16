import re
from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist, ValidationError
from django.db import models
from .validators import(
    validar_cuit_cuil, validar_dni, validar_nombre_persona,
    validar_razon_social, limpiar_telefono,  validar_dni_en_cuil,
)


class Duenio(models.Model):
    """Tabla base: una persona fisica o una organizacion (persona juridica).
    Ser dueño de una mascota no es un campo: es figurar en MascotaDuenio
    (app mascotas).
    """
    class MotivoSuspension(models.TextChoices):
        BAJA_VOLUNTARIA = 'BAJA', 'Baja voluntaria'
        FALLECIMIENTO = 'FALLECIMIENTO', 'Fallecimiento'
        DUPLICADO = 'DUPLICADO', 'Duplicado'
        OTRO = 'OTRO', 'Otro'

    nombre = models.CharField(max_length=100)
    cuit_cuil = models.CharField(
        'CUIT/CUIL',
        max_length=11,
        unique=True,
        validators=[validar_cuit_cuil],
    )
    email = models.EmailField(blank=True)
    telefono = models.CharField(max_length=30, blank=True)
    direccion = models.CharField('direccion', max_length=200, blank=True)
    activo = models.BooleanField(default=True)
    fecha_suspension = models.DateTimeField(null=True, blank=True)
    motivo_suspension = models.CharField(
        max_length=15,
        blank=True,
        choices=MotivoSuspension.choices,
    )


    class Meta:
        verbose_name = 'dueño'
        verbose_name_plural = 'dueños'
        ordering = ['nombre']

    def clean(self):
        errores = {}
        self.nombre = re.sub(r'\s+', ' ', (self.nombre or '').strip())
        self.direccion = re.sub(r'\s+', ' ', (self.direccion or '').strip())
        self.email = (self.email or '').strip().lower()

        if self.telefono:
            try:
                   self.telefono = limpiar_telefono(self.telefono)
            except ValidationError as e:
                errores['telefono'] = e

        if self.activo and (self.fecha_suspension or self.motivo_suspension):
            errores['__all__'] = 'Un dueño activo no debe tener fecha ni motivo de suspensión.'
        if not self.activo and not (self.fecha_suspension and self.motivo_suspension):
            errores['__all__'] = 'Para suspender un dueño se debe completar fecha y motivo.'

        if errores:
            raise ValidationError(errores)

    def __str__(self):
        for relacion in ('personafisica', 'personajuridica'):
            try:
                return str(getattr(self, relacion))
            except ObjectDoesNotExist:
                continue
        return self.nombre

    
class PersonaFisica(Duenio):
    apellido = models.CharField(max_length=100)
    dni = models.CharField('DNI', max_length=8, unique=True, validators=[validar_dni])
    fecha_nacimiento = models.DateField()
    # Cuenta del portal (usuario de Django). Opcional: alguien que llega a la
    # veterinaria sin cuenta se carga igual. El nombre de usuario es el DNI.
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='persona_fisica',
    )

    class Meta:
        verbose_name = 'persona física'
        verbose_name_plural = 'personas físicas'
        ordering = ['apellido', 'nombre']


    def clean(self):
        super().clean()
        errores = {}
        self.apellido = re.sub(r'\s+', ' ', (self.apellido or '').strip())

        for campo, etiqueta in [('nombre', self.nombre),('apellido', self.apellido)]:
            if campo == 'nombre':
                valor = self.nombre
            else:
                valor = self.apellido
            if valor:
                try:
                    validar_nombre_persona(valor)
                    setattr(self, campo, valor.title())
                except ValidationError as e:
                    errores[campo] = e                                  
    
        try:
            validar_dni_en_cuil(self.dni, self.cuit_cuil)
        except ValidationError as e:
            errores['cuit_cuil'] = e

        if errores:
            raise ValidationError(errores)

    def __str__(self):
        return f'{self.apellido}, {self.nombre} (DNI {self.dni})'


class PersonaJuridica(Duenio):
    # Sin campos propios: el nombre de la organizacion va en Duenio.nombre.
    # No tiene usuario, asi que las organizaciones no entran al portal.

    class Meta:
        verbose_name = 'persona jurídica'
        verbose_name_plural = 'personas jurídicas'
        ordering = ['nombre']

    def clean(self):
        super().clean()
        if self.nombre:
            try:
                validar_razon_social(self.nombre)
            except ValidationError as e:
                raise ValidationError({'nombre': e})    
                
    def __str__(self):
        return f'{self.nombre} (CUIT {self.cuit_cuil})'