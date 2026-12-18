"""Formularios de oficina. Las reglas de fondo viven en el modelo y en servicios.py."""
from django import forms
from django.contrib.auth.forms import BaseUserCreationForm, SetPasswordForm
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from . import servicios
from .models import Actividad, CategoriaGasto, Empleado, FechaEspecial, Gasto, PaginaWeb, Promocion
from .numeros import mes_actual

CAMPO_FECHA = forms.DateInput(attrs={"type": "date", "class": "form-control"}, format="%Y-%m-%d")
MAXIMO_DIAS = 366


def _clases(form):
    """Les pone a los campos las clases de Bootstrap (los de Django vienen sin ellas)."""
    for campo in form.fields.values():
        if not isinstance(campo.widget, (forms.CheckboxInput, forms.FileInput)):
            campo.widget.attrs.setdefault("class", "form-select" if isinstance(campo.widget, forms.Select) else "form-control")


def _sin_decimales(monto):
    """25000.00 se muestra como 25000; con centavos se deja como está."""
    return int(monto) if monto is not None and monto == int(monto) else monto


class RangoForm(forms.Form):
    """Período de las pantallas Números y Gastos (GET). Sin datos, va del día 1 de este mes a hoy."""

    desde = forms.DateField(label="Desde", required=False, widget=CAMPO_FECHA)
    hasta = forms.DateField(label="Hasta", required=False, widget=CAMPO_FECHA)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.initial["desde"], self.initial["hasta"] = mes_actual()

    def clean(self):
        """Completa lo que falte con el mes actual y revisa el orden y el largo."""
        datos = super().clean()
        primero, hoy = mes_actual()
        desde = datos.get("desde") or primero
        hasta = datos.get("hasta") or hoy
        if desde > hasta:
            raise ValidationError("La fecha «Desde» no puede ser posterior a «Hasta». Revisá las fechas.")
        if (hasta - desde).days + 1 > MAXIMO_DIAS:
            raise ValidationError("Elegí un período de hasta un año (366 días).")
        datos["desde"], datos["hasta"] = desde, hasta
        return datos

    def rango(self):
        """(desde, hasta) elegidos; si no hay o están mal, el mes actual."""
        if self.is_bound and self.is_valid():
            return self.cleaned_data["desde"], self.cleaned_data["hasta"]
        return mes_actual()


class EmpleadoForm(forms.ModelForm):
    """Alta y edición de un empleado. El sueldo solo se carga al dar de alta (después, "Cambiar sueldo")."""

    class Meta:
        model = Empleado
        fields = ["nombre", "dni", "puesto", "sueldo_mensual", "fecha_ingreso", "art", "poliza"]
        widgets = {"fecha_ingreso": CAMPO_FECHA}
        labels = {"sueldo_mensual": "Sueldo por mes"}

    def __init__(self, *args, es_uno_mismo=False, **kwargs):
        super().__init__(*args, **kwargs)
        _clases(self)
        if self.instance.pk:
            del self.fields["sueldo_mensual"]
        if es_uno_mismo:  # nadie se cambia el puesto a sí mismo
            self.fields["puesto"].disabled = True
            self.fields["puesto"].help_text = "No podés cambiar tu propio puesto. Pedile a otra persona que lo haga."


class CambioSueldoForm(forms.Form):
    """Sueldo nuevo de un empleado y desde qué día vale."""

    sueldo = forms.DecimalField(
        label="Nuevo sueldo por mes", min_value=0, max_digits=12, decimal_places=2,
        widget=forms.NumberInput(attrs={"class": "form-control", "min": 0}),
    )
    desde = forms.DateField(label="Desde qué día", widget=CAMPO_FECHA)

    def __init__(self, *args, empleado, **kwargs):
        super().__init__(*args, **kwargs)
        self.empleado = empleado
        # Lo último entre el día 1 de este mes y el ingreso: no se toca un mes ya cerrado.
        self.fields["desde"].initial = max(timezone.localdate().replace(day=1), empleado.fecha_ingreso)
        self.fields["sueldo"].initial = _sin_decimales(empleado.sueldo_actual)

    def clean_desde(self):
        desde = self.cleaned_data["desde"]
        if desde < self.empleado.fecha_ingreso:
            raise ValidationError(
                f"{self.empleado.primer_nombre} entró el {self.empleado.fecha_ingreso:%d/%m/%Y}. "
                "Elegí esa fecha o una posterior."
            )
        return desde


class BajaForm(forms.Form):
    """Último día de trabajo de quien se va."""

    fecha = forms.DateField(label="Último día de trabajo", widget=CAMPO_FECHA)

    def __init__(self, *args, empleado, **kwargs):
        super().__init__(*args, **kwargs)
        self.empleado = empleado
        self.fields["fecha"].initial = timezone.localdate()
        self.fields["fecha"].widget.attrs["max"] = timezone.localdate().isoformat()

    def clean_fecha(self):
        fecha = self.cleaned_data["fecha"]
        if fecha > timezone.localdate():
            raise ValidationError("El último día no puede ser futuro. Poné hoy o un día anterior.")
        if fecha < self.empleado.fecha_ingreso:
            raise ValidationError(
                f"{self.empleado.primer_nombre} entró el {self.empleado.fecha_ingreso:%d/%m/%Y}. "
                "El último día no puede ser anterior."
            )
        return fecha


def _textos_de_clave(form, clave, repetida):
    """Etiquetas y ayuda cortas; los controles de seguridad siguen siendo los de Django."""
    form.fields[clave].label = "Clave"
    form.fields[clave].help_text = "8 caracteres o más, con letras y números, que no sea fácil de adivinar."
    form.fields[repetida].label = "Repetí la clave"
    form.fields[repetida].help_text = ""


class AccesoNuevoForm(BaseUserCreationForm):
    """Usuario y clave (dos veces) para que un empleado entre al sistema."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _clases(self)
        self.fields["username"].label = "Usuario"
        self.fields["username"].help_text = "Con este nombre va a entrar al sistema."
        _textos_de_clave(self, "password1", "password2")


class AccesoClaveForm(SetPasswordForm):
    """Clave nueva para el usuario que el empleado ya tiene."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _clases(self)
        _textos_de_clave(self, "new_password1", "new_password2")


class GastoForm(forms.ModelForm):
    """Cargar o corregir un gasto. La categoría se elige de la lista o se escribe una nueva."""

    categoria_nueva = forms.CharField(
        label="¿No está? Escribí una nueva", max_length=40, required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )

    class Meta:
        model = Gasto
        fields = ["monto", "categoria", "detalle", "fecha"]
        widgets = {
            "monto": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "detalle": forms.TextInput(attrs={"class": "form-control"}),
            "fecha": CAMPO_FECHA,
        }
        labels = {"detalle": "Detalle (opcional)"}
    field_order = ["monto", "categoria", "categoria_nueva", "detalle", "fecha"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _clases(self)
        categoria = self.fields["categoria"]
        categoria.required = False
        categoria.empty_label = "Elegí una"
        self.fields["fecha"].widget.attrs["max"] = timezone.localdate().isoformat()
        if self.instance.pk:
            self.initial["monto"] = _sin_decimales(self.instance.monto)

    def clean(self):
        """Exactamente una de las dos categorías. Si la nueva ya existe, se usa la que había."""
        datos = super().clean()
        elegida = datos.get("categoria")
        nueva = " ".join((datos.get("categoria_nueva") or "").split())
        if elegida and nueva:
            self.add_error("categoria_nueva", "Elegí una categoría de la lista o escribí una nueva, pero no las dos.")
        elif not elegida and not nueva:
            self.add_error("categoria", "Elegí una categoría de la lista o escribí una nueva.")
        elif nueva:
            existente = servicios.buscar_categoria(nueva)
            if existente:
                datos["categoria"] = existente
            else:
                try:
                    CategoriaGasto(nombre=nueva).full_clean()
                except ValidationError as error:
                    for mensaje in error.messages:
                        self.add_error("categoria_nueva", mensaje)
        return datos

    def save(self, commit=True):
        """Si la categoría es nueva, se crea junto con el gasto (todo o nada)."""
        with transaction.atomic():
            if not self.instance.categoria_id:
                nueva = " ".join(self.cleaned_data["categoria_nueva"].split())
                self.instance.categoria = servicios.categoria_para(nueva)
            return super().save(commit)


class ActividadForm(forms.ModelForm):
    """Alta y edición de una actividad."""

    class Meta:
        model = Actividad
        fields = ["nombre", "descripcion", "dia", "hora", "lugar", "precio", "semanal"]
        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": 3}),
            "dia": CAMPO_FECHA,
            "hora": forms.TimeInput(attrs={"type": "time", "class": "form-control"}, format="%H:%M"),
            "precio": forms.NumberInput(attrs={"min": 0}),
        }
        labels = {"descripcion": "Descripción (opcional)"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _clases(self)
        if self.instance.pk:
            self.initial["precio"] = _sin_decimales(self.instance.precio)


class PromocionForm(forms.ModelForm):
    """Alta de una promoción."""

    class Meta:
        model = Promocion
        fields = ["nombre", "descuento", "desde", "hasta", "mensaje"]
        widgets = {
            "descuento": forms.NumberInput(attrs={"min": 5, "max": 40}),
            "desde": CAMPO_FECHA,
            "hasta": CAMPO_FECHA,
            "mensaje": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _clases(self)


class PaginaWebForm(forms.ModelForm):
    """Lo poco que se puede cambiar de la portada (D-119)."""

    class Meta:
        model = PaginaWeb
        fields = ["tema", "hasta", "titulo", "texto"]
        widgets = {"tema": forms.RadioSelect, "hasta": CAMPO_FECHA, "texto": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _clases(self)


class FechaEspecialForm(forms.ModelForm):
    """Alta y edición de una fecha especial."""

    class Meta:
        model = FechaEspecial
        fields = ["titulo", "texto", "ingreso", "egreso"]
        widgets = {"ingreso": CAMPO_FECHA, "egreso": CAMPO_FECHA, "texto": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _clases(self)


class CierreCajaForm(forms.Form):
    """Cuánto efectivo se contó. `esperado` viaja escondido para avisar si cambió mientras se contaba."""

    contado = forms.DecimalField(
        label="¿Cuánto efectivo contaste?", min_value=0, max_digits=12, decimal_places=2,
        help_text="Sin contar el cambio con el que empezaste el día.",
        widget=forms.NumberInput(attrs={"class": "form-control form-control-lg", "min": 0}),
    )
    nota = forms.CharField(
        label="Aclaración (si no coincide)", max_length=160, required=False,
        help_text="Por ejemplo: saqué $ 5.000 para comprar pan.",
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    esperado = forms.DecimalField(max_digits=12, decimal_places=2, widget=forms.HiddenInput)
