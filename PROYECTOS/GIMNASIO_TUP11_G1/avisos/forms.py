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

    def __init__(self, *args, solo_mensaje=False, **kwargs):
        super().__init__(*args, **kwargs)
        if solo_mensaje:
            self.fields['tipo'].disabled = True
            self.fields['tipo'].initial = Tipo.MENSAJE
        ayudar(self, {
            'titulo': 'Ej.: 20% de descuento en diciembre',
            'mensaje': 'Ej.: Pagando antes del 15 tenés un 20% de descuento.',
        }, {
            'clase': 'Elegí una clase para avisar solo a sus inscriptos, o '
                     'dejalo así para avisar a todos.',
        })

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
