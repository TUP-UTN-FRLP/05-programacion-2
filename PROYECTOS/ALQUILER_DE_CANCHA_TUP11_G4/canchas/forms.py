from django import forms
from django.core.exceptions import ValidationError

from canchas.models import Cancha, CanchaBasquet, CanchaFutbol
from canchas.validaciones import (
    validar_cantidad_jugadores_futbol,
    validar_nombre_cancha,
    validar_precio_hora,
)


class CanchaForm(forms.Form):
    TIPO_BASQUET = "basquet"
    TIPO_FUTBOL = "futbol"
    OPCIONES_DEPORTE = [
        (TIPO_BASQUET, "Básquet (10 jugadores fijos)"),
        (TIPO_FUTBOL, "Fútbol"),
    ]

    TECHO_VACIO = ""
    TECHO_SI = "true"
    TECHO_NO = "false"
    OPCIONES_TECHO = [
        (TECHO_VACIO, "---------"),
        (TECHO_SI, "Sí (techada)"),
        (TECHO_NO, "No (descubierta)"),
    ]

    tipo_deporte = forms.ChoiceField(
        label="Tipo de cancha",
        choices=OPCIONES_DEPORTE,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    nombre = forms.CharField(
        label="Nombre de la cancha",
        max_length=100,
        validators=[validar_nombre_cancha],
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Ej: Cancha 1 - Principal",
            }
        ),
    )
    precio_hora = forms.DecimalField(
        label="Precio por hora ($)",
        max_digits=10,
        decimal_places=2,
        validators=[validar_precio_hora],
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "placeholder": "Ej: 15000.00",
                "step": "0.01",
                "min": "0.01",
            }
        ),
    )
    monto_sena = forms.IntegerField(
        label="Monto de seña ($)",
        required=False,
        initial=10000,
        min_value=0,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "placeholder": "Ej: 10000",
                "step": "500",
                "min": "0",
            }
        ),
        help_text="Monto fijo en pesos que se solicita como seña para reservar esta cancha.",
    )
    cantidad_jugadores = forms.IntegerField(
        label="Cantidad de jugadores",
        required=False,
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "placeholder": "Ej: 10, 14, 18 o 22",
                "min": "10",
                "max": "22",
                "step": "2",
            }
        ),
        help_text="Ingresá un número par entre 10 y 22 "
        "(ej: 10 para Fútbol 5, 14 para Fútbol 7, 22 para Fútbol 11).",
    )
    es_techada = forms.ChoiceField(
        label="¿Es techada?",
        choices=OPCIONES_TECHO,
        required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
        help_text="Obligatorio para Fútbol. En Básquet viene techada por "
        "defecto, pero podés cambiarlo.",
    )
    estado = forms.BooleanField(
        label="Disponible para reservar",
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )

    def clean_monto_sena(self):
        valor = self.cleaned_data.get("monto_sena")
        if valor is None:
            return (
                self.instance.monto_sena
                if self.instance is not None
                else 10000
            )
        return valor

    def __init__(self, *args, instance=None, **kwargs):
        self.instance = instance
        super().__init__(*args, **kwargs)

        if self.instance is not None:
            es_futbol = hasattr(self.instance, "canchafutbol")
            tipo_actual = self.TIPO_FUTBOL if es_futbol else self.TIPO_BASQUET
            techada_actual = self.instance.es_techada

            self.fields["tipo_deporte"].initial = tipo_actual
            self.fields["tipo_deporte"].disabled = True
            self.fields["nombre"].initial = self.instance.nombre
            self.fields["precio_hora"].initial = self.instance.precio_hora
            self.fields["monto_sena"].initial = self.instance.monto_sena
            self.fields["estado"].initial = self.instance.estado
            self.fields["es_techada"].initial = (
                self.TECHO_SI if techada_actual else self.TECHO_NO
            )

            if es_futbol:
                self.fields["cantidad_jugadores"].initial = (
                    self.instance.canchafutbol.cantidad_jugadores
                )
            else:
                self.fields["cantidad_jugadores"].disabled = True
        else:
            tipo_seleccionado = None
            if self.is_bound:
                tipo_seleccionado = self.data.get("tipo_deporte")
            if not tipo_seleccionado:
                tipo_seleccionado = self.TIPO_BASQUET

            if tipo_seleccionado == self.TIPO_BASQUET:
                self.fields["es_techada"].initial = self.TECHO_SI
            else:
                self.fields["es_techada"].initial = self.TECHO_VACIO

    def clean_nombre(self):
        nombre = " ".join(self.cleaned_data.get("nombre", "").split())
        consulta = Cancha.objects.filter(nombre__iexact=nombre)
        if self.instance is not None:
            consulta = consulta.exclude(pk=self.instance.pk)
        if consulta.exists():
            raise ValidationError(
                "Ya existe una cancha registrada con ese nombre."
            )
        return nombre

    def clean(self):
        cleaned_data = super().clean()
        tipo = cleaned_data.get("tipo_deporte")
        cantidad = cleaned_data.get("cantidad_jugadores")
        techo_valor = cleaned_data.get("es_techada")

        if techo_valor == self.TECHO_SI:
            es_techada_bool = True
        elif techo_valor == self.TECHO_NO:
            es_techada_bool = False
        else:
            es_techada_bool = None

        if tipo == self.TIPO_FUTBOL:
            if cantidad is None:
                self.add_error(
                    "cantidad_jugadores",
                    "Debés indicar la cantidad de jugadores para una "
                    "cancha de Fútbol.",
                )
            else:
                try:
                    validar_cantidad_jugadores_futbol(cantidad)
                except ValidationError as error:
                    self.add_error("cantidad_jugadores", error)

            if es_techada_bool is None:
                self.add_error(
                    "es_techada",
                    "Debés indicar si la cancha de fútbol es techada o no.",
                )
        elif tipo == self.TIPO_BASQUET:
            cleaned_data["cantidad_jugadores"] = None
            if es_techada_bool is None:
                es_techada_bool = True

        cleaned_data["es_techada_bool"] = es_techada_bool
        return cleaned_data

    def save(self):
        nombre = self.cleaned_data["nombre"]
        precio_hora = self.cleaned_data["precio_hora"]
        monto_sena = self.cleaned_data["monto_sena"]
        estado = self.cleaned_data["estado"]
        tipo = self.cleaned_data["tipo_deporte"]
        es_techada = self.cleaned_data["es_techada_bool"]

        if self.instance is None:
            if tipo == self.TIPO_FUTBOL:
                return CanchaFutbol.objects.create(
                    nombre=nombre,
                    precio_hora=precio_hora,
                    monto_sena=monto_sena,
                    estado=estado,
                    cantidad_jugadores=self.cleaned_data["cantidad_jugadores"],
                    es_techada=es_techada,
                )
            return CanchaBasquet.objects.create(
                nombre=nombre,
                precio_hora=precio_hora,
                monto_sena=monto_sena,
                estado=estado,
                es_techada=es_techada,
            )

        if hasattr(self.instance, "canchafutbol"):
            cancha_especifica = self.instance.canchafutbol
            cancha_especifica.nombre = nombre
            cancha_especifica.precio_hora = precio_hora
            cancha_especifica.monto_sena = monto_sena
            cancha_especifica.estado = estado
            cancha_especifica.cantidad_jugadores = (
                self.cleaned_data["cantidad_jugadores"]
            )
            cancha_especifica.es_techada = es_techada
            cancha_especifica.save()
            return cancha_especifica

        cancha_especifica = self.instance.canchabasquet
        cancha_especifica.nombre = nombre
        cancha_especifica.precio_hora = precio_hora
        cancha_especifica.monto_sena = monto_sena
        cancha_especifica.estado = estado
        cancha_especifica.es_techada = es_techada
        cancha_especifica.save()
        return cancha_especifica
