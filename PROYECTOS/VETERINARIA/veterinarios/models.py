from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import models

from duenios.validators import validar_dni, validar_nombre_persona

from .validators import validar_matricula


class Veterinario(models.Model):
    """Modelo propio, independiente de Persona.

    Costo aceptado en el DER: una veterinaria que también es dueña se carga dos
    veces (en PersonaFisica para ser dueña y acá para atender).
    """

    user = models.OneToOneField(settings.AUTH_USER_MODEL,
                                on_delete=models.PROTECT,
                                null=True, blank=True,
                                editable=False,
                                related_name='veterinario')
    nombre = models.CharField(max_length=100)
    apellido = models.CharField(max_length=100)
    dni = models.CharField('DNI', max_length=8, unique=True, validators=[validar_dni])
    matricula = models.CharField(max_length=20, unique=True)
    especialidad = models.CharField(max_length=100, blank=True)

    class Meta:
        verbose_name = 'veterinario'
        verbose_name_plural = 'veterinarios'
        ordering = ['apellido', 'nombre']

    def normalizar(self):
        # Una sola regla de limpieza, usada al validar y al guardar.
        self.nombre = ' '.join((self.nombre or '').split()).title()
        self.apellido = ' '.join((self.apellido or '').split()).title()
        self.matricula = ' '.join((self.matricula or '').split()).upper()
        self.especialidad = ' '.join((self.especialidad or '').split()).capitalize()

    def clean(self):
        self.normalizar()
        errores = {}
        for campo in ('nombre', 'apellido'):
            valor = getattr(self, campo)
            if valor:
                try:
                    validar_nombre_persona(valor)
                except ValidationError as e:
                    errores[campo] = e
        try:
            validar_matricula(self.matricula)
        except ValidationError as e:
            errores['matricula'] = e
        if self.matricula and 'matricula' not in errores:
            repetida = Veterinario.objects.filter(matricula__iexact=self.matricula).exclude(pk=self.pk)
            if repetida.exists():
                errores['matricula'] = 'Ya existe un veterinario con esa matrícula.'
        if errores:
            raise ValidationError(errores)

    def _crear_o_actualizar_usuario(self, clave_plana=None):
        """Crea el User con is_staff o actualiza el existente.

        `clave_plana` viene del formulario solo al crear.
        """
        User = get_user_model()
        if not self.user_id:
            self.user = User.objects.create_user(
                username=self.dni,
                password=clave_plana,
                first_name=self.nombre,
                last_name=self.apellido,
                is_staff=True,
            )
        elif not self.user.is_staff:
            self.user.is_staff = True
            self.user.save(update_fields=['is_staff'])

    def save(self, *args, **kwargs):
        self.normalizar()
        # La clave llega desde el formulario vía _clave_plana (atributo temporal).
        clave = getattr(self, '_clave_plana', None)
        self._crear_o_actualizar_usuario(clave_plana=clave)
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.apellido}, {self.nombre} (MP {self.matricula})'
