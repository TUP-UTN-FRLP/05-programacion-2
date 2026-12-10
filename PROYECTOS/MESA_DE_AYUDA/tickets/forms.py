from django import forms

from mesaayuda.formularios import BootstrapFormMixin, ordenar_opciones, sin_acentos
from usuarios.models import Usuario

from .models import Ticket


class TicketForm(BootstrapFormMixin, forms.ModelForm):
    """Alta de ticket. El solicitante es quien ingresó; el estado arranca 'abierto'."""

    class Meta:
        model = Ticket
        fields = ["categoria", "asunto", "descripcion"]
        labels = {"categoria": "Categoría", "descripcion": "Descripción"}
        widgets = {"descripcion": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["categoria"].empty_label = "Elegí una categoría…"


class ComentarioForm(BootstrapFormMixin, forms.Form):
    texto = forms.CharField(
        label="Comentario",
        widget=forms.Textarea(attrs={"rows": 1, "placeholder": "Escribí un comentario…", "class": "chat-texto"}),
    )


class InternoChoiceField(forms.ModelChoiceField):
    """Muestra a cada interno junto con su área: 'Soporte — Rodolfo Zualet'."""

    def label_from_instance(self, usuario):
        return f"{usuario.rol} — {usuario.nombre}"


class AsignarForm(BootstrapFormMixin, forms.Form):
    asignado = InternoChoiceField(
        label="Asignar o derivar a",
        queryset=Usuario.objects.filter(rol__interno=True).select_related("rol").order_by("rol__nombre", "nombre"),
        empty_label="Elegí persona y área…",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        ordenar_opciones(self.fields["asignado"], lambda u: (sin_acentos(u.rol.nombre), sin_acentos(u.nombre)))


class ResolverForm(BootstrapFormMixin, forms.Form):
    respuesta = forms.CharField(
        label="Solución",
        widget=forms.Textarea(attrs={"rows": 4}),
        help_text="Es lo que va a leer el usuario. Sin respuesta no se puede cerrar.",
    )
