from django import forms

from clases.models import Clase
from gimnasio.formularios import EstiloBootstrapMixin, ayudar
from socios.models import Socio
from .models import Aviso, Tipo


class AvisoForm(EstiloBootstrapMixin, forms.ModelForm):
    clase = forms.ModelChoiceField(
        queryset=Clase.objects.prefetch_related('dias'),
        required=False,
        empty_label='Todos los socios activos',
        label='Enviar a los inscriptos de',
    )

    class Meta:
        model = Aviso
        fields = ['tipo', 'titulo', 'mensaje']
        widgets = {'mensaje': forms.Textarea(attrs={'rows': 4})}

    def __init__(self, *args, solo_mensaje=False, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        if solo_mensaje:
            self.fields['tipo'].disabled = True
            self.fields['tipo'].initial = Tipo.MENSAJE
        ayudar(self, {
            'titulo': 'Cambio de horario',
            'mensaje': 'La clase de Yoga del lunes empieza a las 9:30',
        }, {
            'clase': 'Elegí una clase para avisar solo a sus inscriptos, o '
                     'dejalo así para avisar a todos.',
        })
        # El entrenador solo avisa a los inscriptos de sus clases
        if usuario and not usuario.has_perm('clases.elegir_entrenador'):
            campo = self.fields['clase']
            campo.queryset = Clase.objects.filter(
                entrenador=usuario
            ).prefetch_related('dias')
            campo.required = True
            campo.empty_label = 'Elegí una de tus clases'

    def clean(self):
        datos = super().clean()
        self.socios = Socio.objects.filter(activo=True)
        if datos.get('clase'):
            self.socios = self.socios.filter(
                inscripciones__clase=datos['clase']
            )
        if not self.socios.exists():
            raise forms.ValidationError('No hay socios para avisar.')
        return datos
