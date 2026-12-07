from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q


from canchas.models import Cancha
from clientes.models import Cliente
from reservas.models import Reserva
from clientes.validaciones import (
    validar_dni,
    validar_nombre,
    validar_telefono,
)
from reservas.servicios import crear_reserva, validar_reserva


class ReservaForm(forms.ModelForm):
    OPCIONES_HORAS = [
        (1, "1 hora"),
        (2, "2 horas"),
        (3, "3 horas"),
    ]

    horas = forms.TypedChoiceField(
        label="Duración",
        choices=OPCIONES_HORAS,
        coerce=int,
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class Meta:
        model = Reserva
        fields = [
            "cliente",
            "cancha",
            "fecha",
            "hora_inicio",
            "horas",
            "estado",
        ]
        labels = {
            "cliente": "Cliente",
            "cancha": "Cancha",
            "fecha": "Fecha",
            "hora_inicio": "Hora de inicio",
            "horas": "Duración",
            "estado": "Estado de pago",
        }
        widgets = {
            "cliente": forms.Select(attrs={"class": "form-select"}),
            "cancha": forms.Select(attrs={"class": "form-select"}),
            "fecha": forms.DateInput(
                format="%Y-%m-%d",
                attrs={"class": "form-control", "type": "date"},
            ),
            "hora_inicio": forms.TimeInput(
                format="%H:%M",
                attrs={"class": "form-control", "type": "time"},
            ),
            "estado": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cliente"].queryset = Cliente.objects.all()

        if self.instance and self.instance.pk and self.instance.cancha_id:
            self.fields["cancha"].queryset = Cancha.objects.filter(
                Q(estado=True) | Q(pk=self.instance.cancha_id)
            )
        else:
            self.fields["cancha"].queryset = Cancha.objects.filter(estado=True)

    def clean(self):
        cleaned_data = super().clean()
        cliente = cleaned_data.get("cliente")
        cancha = cleaned_data.get("cancha")
        fecha = cleaned_data.get("fecha")
        hora_inicio = cleaned_data.get("hora_inicio")
        horas = cleaned_data.get("horas")

        if cliente and cancha and fecha and hora_inicio and horas is not None:
            excluir = (
                self.instance
                if self.instance and self.instance.pk
                else None
            )
            try:
                validar_reserva(
                    cliente=cliente,
                    cancha=cancha,
                    fecha=fecha,
                    hora_inicio=hora_inicio,
                    horas=horas,
                    excluir_reserva=excluir,
                )
            except ValidationError as exc:
                raise ValidationError(exc.messages) from exc

        return cleaned_data


class ReservaPublicaForm(forms.Form):
    OPCIONES_HORAS = [
        (1, "1 hora"),
        (2, "2 horas"),
        (3, "3 horas"),
    ]

    nombre = forms.CharField(
        label="Nombre completo",
        max_length=100,
        validators=[validar_nombre],
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Ej: Juan Pérez",
            }
        ),
    )
    dni = forms.CharField(
        label="DNI",
        max_length=8,
        validators=[validar_dni],
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Ej: 35123456",
                "maxlength": "8",
            }
        ),
    )
    telefono = forms.CharField(
        label="Teléfono",
        max_length=25,
        validators=[validar_telefono],
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Ej: 221-555-1234",
            }
        ),
    )
    cancha = forms.ModelChoiceField(
        label="Cancha",
        queryset=Cancha.objects.none(),
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    fecha = forms.DateField(
        label="Fecha",
        widget=forms.DateInput(
            format="%Y-%m-%d",
            attrs={"class": "form-control", "type": "date"},
        ),
    )
    hora_inicio = forms.TimeField(
        label="Hora de inicio",
        widget=forms.TimeInput(
            format="%H:%M",
            attrs={"class": "form-control", "type": "time"},
        ),
    )
    horas = forms.TypedChoiceField(
        label="Duración",
        choices=OPCIONES_HORAS,
        coerce=int,
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cancha"].queryset = Cancha.objects.select_related(
            "canchabasquet",
            "canchafutbol",
        ).filter(estado=True)

    def clean_nombre(self):
        return " ".join(self.cleaned_data.get("nombre", "").split())

    def clean_dni(self):
        return self.cleaned_data.get("dni", "").strip()

    def clean_telefono(self):
        return self.cleaned_data.get("telefono", "").strip()

    def clean(self):
        cleaned_data = super().clean()
        cancha = cleaned_data.get("cancha")
        fecha = cleaned_data.get("fecha")
        hora_inicio = cleaned_data.get("hora_inicio")
        horas = cleaned_data.get("horas")

        if cancha and fecha and hora_inicio and horas is not None:
            cliente_temp = Cliente(
                nombre=cleaned_data.get("nombre", ""),
                dni=cleaned_data.get("dni", ""),
                telefono=cleaned_data.get("telefono", ""),
            )
            try:
                validar_reserva(
                    cliente=cliente_temp,
                    cancha=cancha,
                    fecha=fecha,
                    hora_inicio=hora_inicio,
                    horas=horas,
                )
            except ValidationError as exc:
                raise ValidationError(exc.messages) from exc

        return cleaned_data

    def guardar_reserva(self):
        cliente, creado = Cliente.objects.get_or_create(
            dni=self.cleaned_data["dni"],
            defaults={
                "nombre": self.cleaned_data["nombre"],
                "telefono": self.cleaned_data["telefono"],
            },
        )
        if not creado:
            cliente.nombre = self.cleaned_data["nombre"]
            cliente.telefono = self.cleaned_data["telefono"]
            cliente.save()

        return crear_reserva(
            cliente=cliente,
            cancha=self.cleaned_data["cancha"],
            fecha=self.cleaned_data["fecha"],
            hora_inicio=self.cleaned_data["hora_inicio"],
            horas=self.cleaned_data["horas"],
            estado=Reserva.ESTADO_RESERVADO,
        )
