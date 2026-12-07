"""
Modelo de Usuario Personalizado (CustomUser) para el espacio de coworking.

Extiende AbstractUser e implementa una jerarquía estricta en 3 niveles:
- Nivel 1 (Usuario Común): Genera peticiones/consultas desde su panel.
- Nivel 2 (Administrador): Evalúa peticiones (Aceptar/Denegar) y crea/elimina
  exclusivamente Usuarios Comunes (Nivel 1). Prohibido tocar Nivel 3.
- Nivel 3 (Superadministrador): Evalúa peticiones y crea/elimina tanto
  Administradores (Nivel 2) como Usuarios Comunes (Nivel 1).
"""

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import MinLengthValidator, MaxLengthValidator
from django.db import models
from .validadores import (
    validador_dni_argentino,
    validador_nombre_persona,
    validador_telefono_usuario,
    validar_jerarquia_creacion,
)


class CustomUser(AbstractUser):
    """
    Modelo de usuario personalizado del sistema de coworking con validación
    Backend-First de permisos y jerarquía en tres niveles.
    """

    class NivelJerarquia(models.IntegerChoices):
        """Enumeración de niveles jerárquicos del sistema."""

        # Las etiquetas son las que ve la gente (regla 5: sin niveles numéricos
        # ni "Común"); el número queda solo como valor interno.
        NIVEL_1_COMUN = 1, 'Usuario'
        NIVEL_2_ADMIN = 2, 'Administrador'
        NIVEL_3_SUPERADMIN = 3, 'Superadministrador'

    first_name = models.CharField(
        max_length=80,
        validators=[MinLengthValidator(2), validador_nombre_persona],
        verbose_name='nombre'
    )
    last_name = models.CharField(
        max_length=80,
        validators=[MinLengthValidator(2), validador_nombre_persona],
        verbose_name='apellido'
    )
    email = models.EmailField(
        unique=True,
        verbose_name='correo electrónico'
    )
    dni = models.CharField(
        max_length=8,
        unique=True,
        validators=[validador_dni_argentino],
        verbose_name='DNI',
        help_text='Documento Nacional de Identidad (7 u 8 dígitos sin puntos).'
    )
    telefono = models.CharField(
        max_length=20,
        blank=True,
        validators=[validador_telefono_usuario],
        verbose_name='teléfono de contacto'
    )
    empresa_o_profesion = models.CharField(
        max_length=100,
        blank=True,
        validators=[MaxLengthValidator(100)],
        verbose_name='empresa o actividad profesional'
    )
    nivel_jerarquia = models.PositiveSmallIntegerField(
        choices=NivelJerarquia.choices,
        default=NivelJerarquia.NIVEL_1_COMUN,
        verbose_name='nivel de jerarquía'
    )
    creado_por = models.ForeignKey(
        'self',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='usuarios_creados',
        verbose_name='creado por el administrador'
    )
    fecha_registro = models.DateTimeField(
        auto_now_add=True,
        verbose_name='fecha de alta'
    )

    class Meta:
        verbose_name = 'usuario del coworking'
        verbose_name_plural = 'usuarios del coworking'
        ordering = ['-nivel_jerarquia', 'last_name', 'first_name']

    @property
    def es_usuario_comun(self):
        """Retorna True si el usuario pertenece al Nivel 1 (Usuario Común)."""
        return self.nivel_jerarquia == self.NivelJerarquia.NIVEL_1_COMUN

    @property
    def es_administrador(self):
        """Retorna True si el usuario pertenece al Nivel 2 (Administrador)."""
        return self.nivel_jerarquia == self.NivelJerarquia.NIVEL_2_ADMIN

    @property
    def es_superadministrador(self):
        """Retorna True si el usuario pertenece al Nivel 3 (Superadministrador)."""
        return self.nivel_jerarquia == self.NivelJerarquia.NIVEL_3_SUPERADMIN

    @property
    def tiene_acceso_administrativo(self):
        """Retorna True si el usuario es Administrador (Nivel 2) o Superadministrador (Nivel 3)."""
        return self.nivel_jerarquia in (
            self.NivelJerarquia.NIVEL_2_ADMIN,
            self.NivelJerarquia.NIVEL_3_SUPERADMIN,
        )

    def puede_gestionar_usuario(self, usuario_objetivo):
        """
        Evalúa si el usuario actual posee permisos jerárquicos para modificar o eliminar
        al `usuario_objetivo`:
        - Nadie puede eliminarse a sí mismo desde el gestor.
        - Nivel 1: Sin permisos.
        - Nivel 2 (Administrador): Solo puede gestionar usuarios de Nivel 1 (Usuario Común).
          Tiene estrictamente prohibido tocar usuarios de Nivel 2 o Nivel 3.
        - Nivel 3 (Superadministrador): Puede gestionar usuarios de Nivel 1 y Nivel 2,
          y otros usuarios según la jerarquía máxima.
        """
        if not self.pk or usuario_objetivo.pk == self.pk:
            return False

        if self.es_usuario_comun:
            return False

        if self.es_administrador:
            return usuario_objetivo.nivel_jerarquia == self.NivelJerarquia.NIVEL_1_COMUN

        if self.es_superadministrador:
            return usuario_objetivo.nivel_jerarquia in (
                self.NivelJerarquia.NIVEL_1_COMUN,
                self.NivelJerarquia.NIVEL_2_ADMIN,
            )

        return False

    @property
    def tiene_historial(self):
        """True si el usuario envió o resolvió peticiones (no conviene borrarlo)."""
        return self.peticiones_realizadas.exists() or self.peticiones_evaluadas.exists()

    def dar_de_baja(self):
        """
        Desactiva la cuenta conservando su historial. Las solicitudes que el
        usuario dejó pendientes se cancelan para que no queden en las bandejas.
        Retorna la cantidad de solicitudes canceladas.
        """
        from django.utils import timezone

        canceladas = 0
        for peticion in self.peticiones_realizadas.filter(estado='PENDIENTE'):
            peticion.estado = 'CANCELADA'
            peticion.observacion_resolucion = 'Cancelada por baja de la cuenta.'
            peticion.fecha_resolucion = timezone.now()
            peticion.save()
            canceladas += 1
        self.is_active = False
        self.save(update_fields=['is_active'])
        return canceladas

    def reactivar(self):
        """Vuelve a habilitar el acceso de una cuenta dada de baja."""
        self.is_active = True
        self.save(update_fields=['is_active'])

    def clean(self):
        """
        Valida las reglas de negocio multi-campo y sincroniza los atributos de staff
        de acuerdo con el nivel de jerarquía asignado.
        """
        super().clean()

        # El correo es la credencial de acceso: se guarda en minúsculas y no puede
        # repetirse aunque difiera solo en mayúsculas (el login no las distingue).
        if self.email:
            self.email = self.email.strip().lower()
            if CustomUser.objects.filter(email__iexact=self.email).exclude(pk=self.pk).exists():
                raise ValidationError({
                    'email': 'Ya existe una cuenta registrada con este correo electrónico.'
                })

        # Validar jerarquía del creador si fue asignado
        if self.creado_por_id:
            validar_jerarquia_creacion(self.creado_por, self.nivel_jerarquia)

        # Sincronización de permisos según nivel de jerarquía
        if self.nivel_jerarquia == self.NivelJerarquia.NIVEL_1_COMUN:
            self.is_staff = False
            self.is_superuser = False
        elif self.nivel_jerarquia == self.NivelJerarquia.NIVEL_2_ADMIN:
            self.is_staff = True
            self.is_superuser = False
        elif self.nivel_jerarquia == self.NivelJerarquia.NIVEL_3_SUPERADMIN:
            self.is_staff = True
            self.is_superuser = True

    @classmethod
    def _dni_libre_para_consola(cls):
        """
        DNI provisorio para superusuarios creados con `createsuperuser`, que no
        pide el DNI. Busca el primero libre desde 10000000 para no chocar con
        el campo único cuando se crea más de un superusuario.
        """
        dni = 10000000
        while cls.objects.filter(dni=str(dni)).exists():
            dni += 1
        return str(dni)

    def save(self, *args, **kwargs):
        """
        Sobrescribe save() invocando self.full_clean() para abortar la transacción
        si no se cumplen las validaciones de modelo y jerarquía.
        """
        # Si fue creado por createsuperuser de consola sin campos extendidos,
        # aseguramos valores válidos por defecto para no romper el comando CLI.
        if self.is_superuser and self.nivel_jerarquia == self.NivelJerarquia.NIVEL_1_COMUN:
            self.nivel_jerarquia = self.NivelJerarquia.NIVEL_3_SUPERADMIN
            if not self.first_name:
                self.first_name = 'Super'
            if not self.last_name:
                self.last_name = 'Administrador'
            if not self.dni:
                self.dni = self._dni_libre_para_consola()

        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f'{self.get_full_name()} ({self.username}) - '
            f'{self.get_nivel_jerarquia_display()}'
        )
