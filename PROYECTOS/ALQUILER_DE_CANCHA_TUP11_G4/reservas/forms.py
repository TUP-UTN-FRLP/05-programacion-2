from datetime import time
from django.db import transaction

from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone

from canchas.models import Cancha
from clientes.models import Cliente
from clientes.validaciones import (
    validar_dni,
    validar_nombre,
    validar_telefono,
)
from reservas.models import ConfiguracionHorario, Reserva
from reservas.servicios import (
    crear_reserva,
    obtener_horas_en_punto_disponibles,
    validar_hora_en_punto,
    validar_reserva,
)


def _construir_choices_horas(horas_time):
    """Convierte una lista de time en choices `(valor_str, etiqueta_HH:MM)`"""
    return [(h.strftime("%H:%M"), h.strftime("%H:%M")) for h in horas_time]


class ConfiguracionHorarioForm(forms.ModelForm):
    """Formulario para configurar horarios, alias y WhatsApp."""

    OPCIONES_HORA_PICO = [
        (time(h, 0).strftime("%H:%M"), time(h, 0).strftime("%H:%M"))
        for h in range(0, 24)
    ]

    hora_apertura = forms.ChoiceField(
        label="Hora de apertura",
        choices=OPCIONES_HORA_PICO,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    hora_cierre = forms.ChoiceField(
        label="Hora de cierre (00:00 = medianoche)",
        choices=OPCIONES_HORA_PICO,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    cierre_mediodia = forms.ChoiceField(
        label="Cierre al mediodía",
        required=False,
        choices=[("", "---------")] + OPCIONES_HORA_PICO,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    apertura_tarde = forms.ChoiceField(
        label="Reapertura de la tarde",
        required=False,
        choices=[("", "---------")] + OPCIONES_HORA_PICO,
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    class Meta:
        model = ConfiguracionHorario
        fields = [
            "abre_de_corrido",
            "hora_apertura",
            "cierre_mediodia",
            "apertura_tarde",
            "hora_cierre",
            "alias_transferencia",
            "whatsapp_contacto",
        ]
        labels = {
            "abre_de_corrido": "Atiende de corrido (sin cerrar al mediodía)",
            "alias_transferencia": "Alias para transferir la seña",
            "whatsapp_contacto": "WhatsApp para recibir comprobantes",
        }
        widgets = {
            "abre_de_corrido": forms.CheckboxInput(
                attrs={"class": "form-check-input"}
            ),
            "alias_transferencia": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Ej: canchero.complejo.mp",
                }
            ),
            "whatsapp_contacto": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Ej: +54 9 221 555-1234",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound and self.instance and self.instance.pk:
            self.fields["hora_apertura"].initial = (
                self.instance.hora_apertura.strftime("%H:%M")
            )
            self.fields["hora_cierre"].initial = (
                self.instance.hora_cierre.strftime("%H:%M")
            )
            if self.instance.cierre_mediodia:
                self.fields["cierre_mediodia"].initial = (
                    self.instance.cierre_mediodia.strftime("%H:%M")
                )
            if self.instance.apertura_tarde:
                self.fields["apertura_tarde"].initial = (
                    self.instance.apertura_tarde.strftime("%H:%M")
                )

    @staticmethod
    def _parsear_hora(valor):
        if not valor:
            return None
        hh, mm = map(int, valor.split(":"))
        return time(hh, mm)

    def clean_hora_apertura(self):
        return self._parsear_hora(self.cleaned_data["hora_apertura"])

    def clean_hora_cierre(self):
        return self._parsear_hora(self.cleaned_data["hora_cierre"])

    def clean_cierre_mediodia(self):
        return self._parsear_hora(self.cleaned_data.get("cierre_mediodia"))

    def clean_apertura_tarde(self):
        return self._parsear_hora(self.cleaned_data.get("apertura_tarde"))

    def clean_alias_transferencia(self):
        alias = self.cleaned_data.get("alias_transferencia", "").strip()
        if not alias:
            raise ValidationError("Ingresá un alias para recibir la seña.")
        return alias

    def clean_whatsapp_contacto(self):
        telefono = self.cleaned_data.get("whatsapp_contacto", "").strip()
        digitos = "".join(c for c in telefono if c.isdigit())
        if len(digitos) < 8:
            raise ValidationError(
                "Ingresá un número de WhatsApp válido con código de área/país."
            )
        return telefono

    @staticmethod
    def _minutos_config(hora, es_cierre=False):
        if hora == time(0, 0) and es_cierre:
            return 24 * 60
        return hora.hour * 60 + hora.minute

    def clean(self):
        cleaned_data = super().clean()
        corrido = cleaned_data.get("abre_de_corrido")
        apertura = cleaned_data.get("hora_apertura")
        cierre = cleaned_data.get("hora_cierre")
        corte = cleaned_data.get("cierre_mediodia")
        tarde = cleaned_data.get("apertura_tarde")

        if corrido:
            cleaned_data["cierre_mediodia"] = None
            cleaned_data["apertura_tarde"] = None
            corte = None
            tarde = None
        else:
            if not corte:
                self.add_error(
                    "cierre_mediodia",
                    "Indicá a qué hora cierra al mediodía.",
                )
            if not tarde:
                self.add_error(
                    "apertura_tarde",
                    "Indicá a qué hora reabre por la tarde.",
                )

        if apertura and cierre:
            min_ap = self._minutos_config(apertura, es_cierre=False)
            min_ci = self._minutos_config(cierre, es_cierre=True)
            if min_ci <= min_ap:
                raise ValidationError(
                    "La hora de cierre debe ser posterior a la apertura."
                )

            if not corrido and corte and tarde:
                min_co = self._minutos_config(corte, es_cierre=False)
                min_ta = self._minutos_config(tarde, es_cierre=False)
                if not (min_ap < min_co < min_ta < min_ci):
                    raise ValidationError(
                        "Revisá el orden horario: apertura < cierre "
                        "mediodía < reapertura tarde < cierre."
                    )

        return cleaned_data


class _CampoHoraEnPuntoMixin:
    """Configura `hora_inicio` como selector de horas en punto válidas."""

    def _configurar_selector_horas(
        self,
        cancha=None,
        fecha=None,
        horas=1,
        excluir_reserva=None,
        hora_actual=None,
    ):
        from datetime import date

        config = ConfiguracionHorario.obtener_activa()
        fecha_consulta = fecha if fecha is not None else date.today()
        cancha_consulta = cancha

        disponibles = list(
            obtener_horas_en_punto_disponibles(
                fecha=fecha_consulta,
                cancha=cancha_consulta,
                horas=horas,
                excluir_reserva=excluir_reserva,
                config=config,
            )
        )

        # Garantiza que la hora original de la reserva siempre
        # esté en el desplegable
        if hora_actual is not None and hora_actual not in disponibles:
            disponibles.append(hora_actual)
            disponibles.sort(
                key=lambda h: (24 if h == time(0, 0) else h.hour, h.minute)
            )

        choices = _construir_choices_horas(disponibles)
        if not choices:
            choices = [("", "Sin horarios disponibles")]

        initial_hora = (
            hora_actual.strftime("%H:%M") if hora_actual is not None else None
        )

        self.fields["hora_inicio"] = forms.ChoiceField(
            label="Hora de inicio (en punto)",
            choices=choices,
            initial=initial_hora,
            required=True,
            widget=forms.Select(attrs={"class": "form-select"}),
            help_text="Solo horarios en punto dentro del horario abierto.",
        )

        if initial_hora and not self.is_bound:
            self.initial["hora_inicio"] = initial_hora

    def clean_hora_inicio(self):
        valor = self.cleaned_data.get("hora_inicio")
        if not valor:
            raise ValidationError(
                "No hay horarios en punto disponibles para esa selección."
            )
        try:
            hh, mm = map(int, valor.split(":"))
            hora_obj = time(hh, mm)
        except (ValueError, AttributeError) as exc:
            raise ValidationError("Seleccioná una hora válida.") from exc
        validar_hora_en_punto(hora_obj)
        return hora_obj


class ReservaForm(_CampoHoraEnPuntoMixin, forms.ModelForm):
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

        cancha_sel = None
        fecha_sel = None
        horas_sel = 1
        hora_sel = (
            self.instance.hora_inicio
            if self.instance and self.instance.pk
            else None
        )
        excluir = (
            self.instance if self.instance and self.instance.pk else None
        )

        if self.is_bound:
            cancha_id = self.data.get("cancha")
            if cancha_id:
                try:
                    cancha_pk = int(cancha_id)
                    if cancha_pk > 0:
                        cancha_sel = Cancha.objects.filter(
                            pk=cancha_pk
                        ).first()
                except (ValueError, TypeError):
                    cancha_sel = None
            fecha_txt = self.data.get("fecha")
            if fecha_txt:
                try:
                    from datetime import date

                    fecha_sel = date.fromisoformat(fecha_txt)
                except ValueError:
                    fecha_sel = None
            try:
                horas_sel = int(self.data.get("horas") or 1)
            except (ValueError, TypeError):
                horas_sel = 1
        elif self.instance and self.instance.pk:
            cancha_sel = self.instance.cancha
            fecha_sel = self.instance.fecha
            horas_sel = self.instance.horas

        self._configurar_selector_horas(
            cancha=cancha_sel,
            fecha=fecha_sel,
            horas=horas_sel,
            excluir_reserva=excluir,
            hora_actual=hora_sel,
        )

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


class ReservaPublicaForm(_CampoHoraEnPuntoMixin, forms.Form):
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
    horas = forms.TypedChoiceField(
        label="Duración",
        choices=OPCIONES_HORAS,
        coerce=int,
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        hoy_str = timezone.localdate().isoformat()
        self.fields["fecha"].widget.attrs["min"] = hoy_str
        self.fields["cancha"].queryset = Cancha.objects.select_related(
            "canchabasquet",
            "canchafutbol",
        ).filter(estado=True)

        cancha_sel = None
        fecha_sel = None
        horas_sel = 1

        if self.is_bound:
            cancha_id = self.data.get("cancha")
            if cancha_id:
                try:
                    cancha_pk = int(cancha_id)
                    if cancha_pk > 0:
                        cancha_sel = Cancha.objects.filter(
                            pk=cancha_pk
                        ).first()
                except (ValueError, TypeError):
                    cancha_sel = None
            fecha_txt = self.data.get("fecha")
            if fecha_txt:
                try:
                    from datetime import date

                    fecha_sel = date.fromisoformat(fecha_txt)
                except ValueError:
                    fecha_sel = None
            try:
                horas_sel = int(self.data.get("horas") or 1)
            except (ValueError, TypeError):
                horas_sel = 1

        self._configurar_selector_horas(
            cancha=cancha_sel,
            fecha=fecha_sel,
            horas=horas_sel,
        )

    def clean_nombre(self):
        return " ".join(self.cleaned_data.get("nombre", "").split())

    def clean_dni(self):
        return self.cleaned_data.get("dni", "").strip()

    def clean_telefono(self):
        return self.cleaned_data.get("telefono", "").strip()

    def clean_fecha(self):
        fecha = self.cleaned_data.get("fecha")
        if fecha and fecha < timezone.localdate():
            raise ValidationError(
                "No podés seleccionar una fecha anterior a hoy."
            )
        return fecha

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

    @transaction.atomic
    def guardar_reserva(self):
        cliente, creado = Cliente.objects.get_or_create(
            dni=self.cleaned_data["dni"],
            defaults={
                "nombre": self.cleaned_data["nombre"],
                "telefono": self.cleaned_data["telefono"],
            },
        )
        if not creado:
            nuevo_nombre = self.cleaned_data["nombre"]
            nuevo_telefono = self.cleaned_data["telefono"]
            if (
                cliente.nombre != nuevo_nombre or
                cliente.telefono != nuevo_telefono
            ):
                cliente.nombre = nuevo_nombre
                cliente.telefono = nuevo_telefono
                cliente.save(update_fields=["nombre", "telefono"])

        return crear_reserva(
            cliente=cliente,
            cancha=self.cleaned_data["cancha"],
            fecha=self.cleaned_data["fecha"],
            hora_inicio=self.cleaned_data["hora_inicio"],
            horas=self.cleaned_data["horas"],
            estado=Reserva.ESTADO_RESERVADO,
        )
