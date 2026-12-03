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
    validador_codigo_staff,
    validador_dni_argentino,
    validador_legajo_staff,
    validador_nombre_persona,
    validador_telefono_usuario,
    validar_jerarquia_creacion,
)


class CustomUser(AbstractUser):
    """
    Modelo de usuario personalizado del sistema de coworking con validación
    Backend-First de permisos, credenciales de staff y jerarquía en tres niveles.
    """

    class NivelJerarquia(models.IntegerChoices):
        """Enumeración de niveles jerárquicos del sistema."""

        NIVEL_1_COMUN = 1, 'Nivel 1 - Usuario Común'
        NIVEL_2_ADMIN = 2, 'Nivel 2 - Administrador'
        NIVEL_3_SUPERADMIN = 3, 'Nivel 3 - Superadministrador'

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
    legajo_staff = models.CharField(
        max_length=12,
        unique=True,
        null=True,
        blank=True,
        validators=[validador_legajo_staff],
        verbose_name='legajo administrativo',
        help_text='Obligatorio para Nivel 2 (ADM-XXXX) y Nivel 3 (SUP-XXXX).'
    )
    codigo_seguridad_staff = models.CharField(
        max_length=30,
        blank=True,
        validators=[validador_codigo_staff],
        verbose_name='código de seguridad de staff',
        help_text='Credencial adicional requerida en el formulario de acceso administrativo.'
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

    def clean(self):
        """
        Valida las reglas de negocio multi-campo y sincroniza los atributos de staff
        de acuerdo con el nivel de jerarquía asignado.
        """
        super().clean()

        # Normalizar legajo vacío a None para evitar colisiones de unique con cadenas vacías
        if self.legajo_staff == '':
            self.legajo_staff = None

        # Validar jerarquía del creador si fue asignado
        if self.creado_por_id:
            validar_jerarquia_creacion(self.creado_por, self.nivel_jerarquia)

        # Reglas específicas para Nivel 1 (Usuario Común)
        if self.nivel_jerarquia == self.NivelJerarquia.NIVEL_1_COMUN:
            self.is_staff = False
            self.is_superuser = False
            if self.legajo_staff:
                raise ValidationError({
                    'legajo_staff': 'Un Usuario Común (Nivel 1) no debe poseer legajo administrativo.'
                })
            if self.codigo_seguridad_staff:
                raise ValidationError({
                    'codigo_seguridad_staff': (
                        'Un Usuario Común (Nivel 1) no debe poseer código de seguridad de staff.'
                    )
                })

        # Reglas específicas para Nivel 2 (Administrador)
        elif self.nivel_jerarquia == self.NivelJerarquia.NIVEL_2_ADMIN:
            self.is_staff = True
            self.is_superuser = False
            if not self.legajo_staff:
                raise ValidationError({
                    'legajo_staff': (
                        'Todo Administrador (Nivel 2) requiere un legajo administrativo '
                        '(formato ADM-XXXX).'
                    )
                })
            if not self.codigo_seguridad_staff:
                raise ValidationError({
                    'codigo_seguridad_staff': (
                        'Todo Administrador (Nivel 2) requiere un código de seguridad de staff '
                        'para el formulario de acceso administrativo.'
                    )
                })

        # Reglas específicas para Nivel 3 (Superadministrador)
        elif self.nivel_jerarquia == self.NivelJerarquia.NIVEL_3_SUPERADMIN:
            self.is_staff = True
            self.is_superuser = True
            if not self.legajo_staff:
                raise ValidationError({
                    'legajo_staff': (
                        'Todo Superadministrador (Nivel 3) requiere un legajo administrativo '
                        '(formato SUP-XXXX o ADM-XXXX).'
                    )
                })
            if not self.codigo_seguridad_staff:
                raise ValidationError({
                    'codigo_seguridad_staff': (
                        'Todo Superadministrador (Nivel 3) requiere un código de seguridad de staff.'
                    )
                })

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
                self.dni = '10000000'
            if not self.legajo_staff:
                self.legajo_staff = 'SUP-0001'
            if not self.codigo_seguridad_staff:
                self.codigo_seguridad_staff = 'SUPER-UTN-2026'

        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f'{self.get_full_name()} ({self.username}) - '
            f'{self.get_nivel_jerarquia_display()}'
        )
