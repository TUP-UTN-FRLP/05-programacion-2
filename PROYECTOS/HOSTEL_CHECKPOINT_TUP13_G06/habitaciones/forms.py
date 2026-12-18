"""Formularios de habitaciones (clases de Bootstrap en Meta.widgets, D-40)."""

from django import forms
from django.core.exceptions import ValidationError

from .models import Comodidad, Habitacion, Temporada


class HabitacionForm(forms.ModelForm):
    """Alta y edición de habitaciones (con foto: el template usa enctype multipart)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Un precio entero se muestra sin decimales (45000 y no 45000.00)
        precio = self.initial.get("precio_noche")
        if precio is not None and precio == precio.to_integral_value():
            self.initial["precio_noche"] = int(precio)

    class Meta:
        model = Habitacion
        fields = ["numero", "descripcion", "camas", "capacidad", "precio_noche", "foto", "comodidades"]
        widgets = {
            "numero": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "descripcion": forms.Textarea(attrs={
                "class": "form-control", "rows": 3,
                "placeholder": "Dormitorio mixto con lockers\nLuminoso, con cuchetas de madera y ventana al patio.",
            }),
            "camas": forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 6}),
            "capacidad": forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 6}),
            "precio_noche": forms.NumberInput(attrs={"class": "form-control", "step": 1, "min": 1}),
            "foto": forms.FileInput(attrs={"class": "form-control", "accept": "image/*"}),
            "comodidades": forms.CheckboxSelectMultiple(attrs={"class": "form-check-input"}),
        }


class TemporadaForm(forms.ModelForm):
    """Alta y edición de temporadas: el usuario elige sentido y porcentaje, el form arma el ajuste."""

    SENTIDOS = [("sube", "Más caro"), ("baja", "Más barato")]

    sentido = forms.ChoiceField(
        label="¿El precio sube o baja?", choices=SENTIDOS, initial="sube",
        widget=forms.RadioSelect(attrs={"class": "form-check-input"}),
    )
    porcentaje = forms.IntegerField(
        label="¿Cuánto? (en %)", min_value=1, max_value=200,
        widget=forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 200}),
        help_text="De 1 a 200 si sube, de 1 a 50 si baja.",
    )

    class Meta:
        model = Temporada
        fields = ["nombre", "desde", "hasta"]
        widgets = {
            "nombre": forms.TextInput(attrs={"class": "form-control"}),
            "desde": forms.DateInput(attrs={"class": "form-control", "type": "date"}, format="%Y-%m-%d"),
            "hasta": forms.DateInput(attrs={"class": "form-control", "type": "date"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Al editar, se separan el signo y el número del ajuste guardado
        if self.instance.pk:
            self.initial["sentido"] = "baja" if self.instance.ajuste < 0 else "sube"
            self.initial["porcentaje"] = abs(self.instance.ajuste)

    def clean(self):
        """Arma el ajuste con signo y lo valida con las reglas del modelo."""
        datos = super().clean()
        sentido = datos.get("sentido")
        porcentaje = datos.get("porcentaje")
        if sentido and porcentaje:
            ajuste = -porcentaje if sentido == "baja" else porcentaje
            self.instance.ajuste = ajuste
            try:
                # El campo ajuste no está en el form: se valida a mano con el validador del modelo
                Temporada._meta.get_field("ajuste").clean(ajuste, self.instance)
            except ValidationError as error:
                self.add_error("porcentaje", error)
        return datos


class ComodidadForm(forms.ModelForm):
    """Alta y edición de comodidades."""

    class Meta:
        model = Comodidad
        fields = ["nombre", "icono"]
        widgets = {
            "nombre": forms.TextInput(attrs={"class": "form-control"}),
            "icono": forms.Select(attrs={"class": "form-select"}),
        }


class FiltroCatalogoForm(forms.Form):
    """Filtros GET del catálogo público: comodidades (una o varias) y cantidad de personas."""

    comodidades = forms.ModelMultipleChoiceField(
        queryset=Comodidad.objects.all(), required=False,
        widget=forms.CheckboxSelectMultiple(attrs={"class": "form-check-input"}),
    )
    personas = forms.IntegerField(
        required=False, min_value=1, max_value=6,
        widget=forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 6}),
    )
