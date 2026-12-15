from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from duenios.validators import validar_nombre_persona
from .validators import validar_matricula

class Veterinario(models.Model):
    """Modelo propio, independiente de Persona.

    Costo aceptado en el DER: una veterinaria que también es dueña se carga dos
    veces (en PersonaFisica para ser dueña y acá para atender).
    """

    # Opcional: un veterinario que no usa el sistema no necesita cuenta.
    user = models.OneToOneField(settings.AUTH_USER_MODEL,
                                   on_delete=models.PROTECT,
                                   null=True, blank=True,
                                   related_name='veterinario'
                                   )
    nombre = models.CharField(max_length=100)
    apellido = models.CharField(max_length=100)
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

    def save(self, *args, **kwargs):
        self.normalizar()
        super().save(*args, **kwargs)
   
    def __str__(self):
        return f'{self.apellido}, {self.nombre} (MP {self.matricula})'
