from django import forms
from django.utils.formats import number_format

from platos.models import OpcionPlato


class LineaPedidoForm(forms.Form):
    cantidad = forms.IntegerField(
        min_value=1, initial=1, max_value=2147483647,
        widget=forms.NumberInput(attrs={'class': 'form-control'}),
    )
    alergia_informada = forms.BooleanField(
        label='Alergia informada', required=False,
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input'}),
    )
    detalle_alergia = forms.CharField(
        label='Qué informó el cliente', required=False, max_length=500,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 2}),
    )

    def __init__(self, *args, plato, linea=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.plato = plato
        opciones = list(plato.opciones.all())
        self.opciones_activas = {opcion.pk: opcion for opcion in opciones if opcion.activa}
        seleccionadas = {}
        if linea:
            self.initial.update(
                cantidad=linea['cantidad'],
                alergia_informada=bool(linea['alergia']),
                detalle_alergia=linea['alergia'],
            )
            for opcion in linea['opciones']:
                seleccionadas.setdefault(opcion['tipo'], []).append(opcion['id'])

        self.campos_opciones = []
        for tipo in OpcionPlato.Tipo:
            opciones_tipo = [opcion for opcion in opciones if opcion.tipo == tipo]
            if not opciones_tipo:
                continue
            activas = [opcion for opcion in opciones_tipo if opcion.activa]
            if not activas and tipo != OpcionPlato.Tipo.VARIANTE:
                continue
            self._agregar_campo_opciones(tipo, activas, seleccionadas.get(tipo, []), bool(linea))

    def _agregar_campo_opciones(self, tipo, activas, seleccionadas, editando):
        etiquetas = {
            OpcionPlato.Tipo.INGREDIENTE: 'Ingredientes que se quitan',
            OpcionPlato.Tipo.EXTRA: 'Extras',
        }
        etiqueta = etiquetas.get(tipo, tipo.label)
        opciones = [(opcion.pk, self._etiqueta_opcion(opcion)) for opcion in activas]
        if tipo in (OpcionPlato.Tipo.INGREDIENTE, OpcionPlato.Tipo.EXTRA):
            self.fields[tipo] = forms.TypedMultipleChoiceField(
                label=etiqueta, coerce=int, required=False, choices=opciones,
                initial=seleccionadas, widget=forms.CheckboxSelectMultiple,
            )
        else:
            habitual = next((opcion.pk for opcion in activas if opcion.habitual), None)
            requerida = tipo == OpcionPlato.Tipo.VARIANTE
            self.fields[tipo] = forms.TypedChoiceField(
                label=etiqueta, coerce=int, required=requerida, empty_value=None,
                choices=[('', 'Elegí una variante' if requerida else 'Sin selección'), *opciones],
                initial=next(iter(seleccionadas), None if editando else habitual),
                widget=forms.Select(attrs={'class': 'form-select'}),
            )
        self.fields[tipo].error_messages['invalid_choice'] = 'La opción seleccionada ya no está disponible para este plato.'
        self.campos_opciones.append(self[tipo])

    @staticmethod
    def _etiqueta_opcion(opcion):
        if opcion.recargo:
            recargo = number_format(opcion.recargo, decimal_pos=2, force_grouping=True)
            return f'{opcion.nombre} (+$ {recargo})'
        return opcion.nombre

    def clean(self):
        datos = super().clean()
        for tipo in OpcionPlato.Tipo:
            if tipo not in self.fields and self.data.get(tipo):
                self.add_error(None, 'Una opción seleccionada ya no está disponible para este plato.')
        if datos.get('alergia_informada') and not datos.get('detalle_alergia'):
            self.add_error('detalle_alergia', 'Escribí qué alergia informó el cliente.')
        return datos

    def linea(self):
        seleccionadas = []
        for campo in self.campos_opciones:
            valor = self.cleaned_data.get(campo.name)
            if not valor:
                continue
            ids = dict.fromkeys(valor) if isinstance(valor, list) else [valor]
            for opcion_id in ids:
                opcion = self.opciones_activas[opcion_id]
                seleccionadas.append({'id': opcion.pk, 'tipo': opcion.tipo, 'nombre': opcion.nombre})

        return {
            'plato_id': self.plato.pk,
            'nombre': self.plato.nombre,
            'cantidad': self.cleaned_data['cantidad'],
            'opciones': seleccionadas,
            'alergia': self.cleaned_data['detalle_alergia'] if self.cleaned_data['alergia_informada'] else '',
        }
