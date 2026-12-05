from django import forms
from django.db.models import Q

from canchas.models import Cancha
from clientes.models import Cliente
from reservas.models import Reserva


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
