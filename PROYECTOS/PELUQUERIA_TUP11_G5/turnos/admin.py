from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError

from . import servicios as reglas
from .models import Turno


class TurnoAdminForm(forms.ModelForm):
    """Formulario del admin que aplica las mismas reglas de negocio que el sitio.

    Sin esto, el admin solo ejecutaría las validaciones del modelo y
    permitiría turnos superpuestos, fuera de horario o saltos de estado.
    """

    class Meta:
        model = Turno
        fields = '__all__'

    def clean(self):
        datos = super().clean()
        if self.errors:
            return datos  # primero hay que corregir los errores de cada campo

        # Turno temporal con los datos del formulario (no se guarda acá).
        turno = Turno(
            pk=self.instance.pk,
            cliente=datos['cliente'],
            estilista=datos['estilista'],
            servicio=datos['servicio'],
            fecha_hora=datos['fecha_hora'],
            estado=datos['estado'],
        )
        estado_anterior = self.instance.estado if self.instance.pk else Turno.Estado.PENDIENTE
        if turno.estado != estado_anterior:
            reglas.validar_transicion(turno, estado_anterior, turno.estado)
        reglas.validar_reglas(turno)
        return datos


@admin.register(Turno)
class TurnoAdmin(admin.ModelAdmin):
    form = TurnoAdminForm
    list_display = ['fecha_hora', 'cliente', 'estilista', 'servicio', 'estado']
    list_filter = ['estado', 'estilista', 'servicio', 'fecha_hora']
    search_fields = ['cliente__nombre', 'cliente__apellido', 'cliente__dni', 'estilista__apellido']
    date_hierarchy = 'fecha_hora'
    autocomplete_fields = ['cliente']
    list_select_related = ['cliente', 'estilista', 'servicio']
    actions = ['marcar_confirmados', 'marcar_cancelados']

    @admin.action(description='Confirmar los turnos seleccionados')
    def marcar_confirmados(self, request, queryset):
        self._cambiar_estado(request, queryset, Turno.Estado.CONFIRMADO, 'confirmados')

    @admin.action(description='Cancelar los turnos seleccionados')
    def marcar_cancelados(self, request, queryset):
        self._cambiar_estado(request, queryset, Turno.Estado.CANCELADO, 'cancelados')

    def _cambiar_estado(self, request, queryset, nuevo_estado, palabra):
        """Las acciones masivas también pasan por la capa de servicios."""
        cambiados, rechazados = 0, 0
        for turno in queryset.select_related('servicio'):
            try:
                reglas.cambiar_estado(turno, nuevo_estado)
                cambiados += 1
            except ValidationError:
                rechazados += 1
        self.message_user(request, f'{cambiados} turno(s) {palabra}.')
        if rechazados:
            self.message_user(
                request,
                f'{rechazados} turno(s) no se modificaron porque su estado no lo permite.',
                level='warning',
            )
