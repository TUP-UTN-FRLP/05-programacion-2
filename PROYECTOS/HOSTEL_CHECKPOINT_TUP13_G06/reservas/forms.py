from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q

from habitaciones.models import Habitacion
from huespedes.models import Huesped
from huespedes.mensajes import leer_respuesta
from huespedes.validaciones import limpiar_documento, normalizar_telefono, para_comparar, validar_documento

from .models import Acompanante, Reserva, Resena
from .servicios import HORAS_DE_PLAZO, habitaciones_disponibles
from .validaciones import validar_comprobante

CAMPO_FECHA = forms.DateInput(attrs={"type": "date", "class": "form-control"}, format="%Y-%m-%d")
OPCIONES_DE_PLAZO = [(horas, f"{horas} horas") for horas in HORAS_DE_PLAZO]


class BusquedaDisponibilidadForm(forms.Form):
    """Buscador "¿hay lugar?" (GET): llegada, salida y personas (D-60).

    Valida solo los tipos de dato. Las reglas de fechas las aplica el servicio
    con Reserva.clean(), así no se repiten en dos lugares.
    """

    ingreso = forms.DateField(label="Llegada", widget=CAMPO_FECHA)
    egreso = forms.DateField(label="Salida", widget=CAMPO_FECHA)
    personas = forms.IntegerField(
        label="Personas", min_value=1, max_value=68, initial=2,
        widget=forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 68}),
    )
    # Llega desde la caja de reserva del detalle o desde el paso 2: resalta o elige esa habitación.
    habitacion = forms.ModelChoiceField(
        queryset=Habitacion.objects.filter(activo=True), required=False, widget=forms.HiddenInput,
    )


class EventoForm(BusquedaDisponibilidadForm):
    """Paso 1 de un evento (GET): cómo se llama, cuándo y cuántos son (D-116)."""

    nombre = forms.CharField(
        label="¿Qué festejan?", max_length=80, help_text="Por ejemplo: Cumpleaños de 50 de Ana.",
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    personas = forms.IntegerField(
        label="Cuántas personas", min_value=2, max_value=68,
        widget=forms.NumberInput(attrs={"class": "form-control", "min": 2, "max": 68}),
    )
    # La opción elegida en el paso 2: los números internos de las habitaciones, "3-8-12"
    habitaciones = forms.RegexField(regex=r"^\d+(-\d+)*$", required=False, widget=forms.HiddenInput)
    field_order = ["nombre", "ingreso", "egreso", "personas"]

    def clean_habitaciones(self):
        return [int(pk) for pk in self.cleaned_data["habitaciones"].split("-") if pk]


class RespuestaForm(forms.Form):
    """Donde se pega lo que el huésped contestó por WhatsApp (D-117)."""

    texto = forms.CharField(
        label="Pegá acá lo que te mandó", max_length=8000, error_messages={"required": "Pegá primero la respuesta."},
        widget=forms.Textarea(attrs={
            "class": "form-control", "rows": 5, "placeholder": "Ana Ruiz 30123456\nLuis Paz 32111222",
        }),
    )


class AcompananteForm(forms.ModelForm):
    """Cargar o corregir a una persona a mano. En un evento también se puede cambiar de habitación."""

    class Meta:
        model = Acompanante
        fields = ["nombre", "documento", "reserva"]
        widgets = {
            "nombre": forms.TextInput(attrs={"class": "form-control"}),
            "documento": forms.TextInput(attrs={"class": "form-control"}),
            "reserva": forms.Select(attrs={"class": "form-select"}),
        }
        labels = {"reserva": "Habitación"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        evento = self.instance.reserva.evento
        if evento is None:
            del self.fields["reserva"]
        else:
            self.fields["reserva"].queryset = evento.reservas.exclude(estado=Reserva.CANCELADA)
            self.fields["reserva"].empty_label = None
            self.fields["reserva"].label_from_instance = (
                lambda r: f"Hab. {r.habitacion.numero} (para {r.personas})"
            )


class FiltroReservasForm(forms.Form):
    """Filtros del listado (GET). Los valores inválidos quedan fuera de cleaned_data."""

    VENCIDA = "vencida"  # filtro calculado: esperaba el pago y el plazo pasó

    estado = forms.ChoiceField(
        choices=[("", "Todos")] + Reserva.ESTADOS + [(VENCIDA, "Venció el plazo")], required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    habitacion = forms.ModelChoiceField(
        queryset=Habitacion.objects.all(), required=False, empty_label="Todas",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    huesped = forms.ModelChoiceField(
        queryset=Huesped.objects.all(), required=False, widget=forms.HiddenInput,
    )
    q = forms.CharField(
        max_length=100, required=False, label="Huésped",
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Nombre, documento o teléfono"}),
    )


class DatosReservaForm(forms.Form):
    """Paso 3 de la reserva: quién es el huésped, cómo paga y si ya pagó."""

    AHORA = "ahora"
    OPCIONES_DE_PAGO = [
        (AHORA, "Ya pagó"),
        ("24", "Le guardo el lugar 24 horas"),
        ("2", "Le guardo el lugar 2 horas"),
    ]

    PRIMERA_VEZ, YA_VINO = "si", "no"
    MAXIMO_PARA_ELEGIR = 8

    primera_vez = forms.ChoiceField(
        label="¿Es la primera vez que se aloja acá?", widget=forms.RadioSelect,
        choices=[(PRIMERA_VEZ, "Sí, es la primera vez"), (YA_VINO, "No, ya vino antes")],
        error_messages={"required": "Contanos si es la primera vez que se aloja acá."},
    )
    # Ya vino: se escribe y el navegador filtra la lista (<datalist>, sin JavaScript)
    buscar = forms.CharField(
        label="¿Quién es?", max_length=150, required=False,
        help_text="Escribí el nombre, el teléfono o el documento y elegí de la lista.",
        widget=forms.TextInput(attrs={
            "class": "form-control form-control-lg", "list": "huespedes-conocidos",
            "autocomplete": "off", "placeholder": "Empezá a escribir…",
        }),
    )
    # Solo si lo escrito coincide con más de una persona: se elige entre esas
    huesped = forms.ModelChoiceField(queryset=Huesped.objects.filter(activo=True), required=False)
    nombre = forms.CharField(
        label="Nombre y apellido", max_length=100, required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    telefono = forms.CharField(
        label="WhatsApp", max_length=25, required=False,
        widget=forms.TextInput(attrs={"class": "form-control", "inputmode": "tel"}),
    )
    # Se pueden completar ahora o cuando llega (la llegada los pide)
    documento = forms.CharField(
        label="DNI o pasaporte", max_length=25, required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    pais = forms.CharField(
        label="País", max_length=60, required=False,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    acompanantes = forms.CharField(
        label="Con quiénes viene", max_length=8000, required=False,
        help_text="Nombre, apellido y documento, una persona por renglón. Lo que falte se completa cuando llegan.",
        widget=forms.Textarea(attrs={
            "class": "form-control", "rows": 3, "placeholder": "Luis Paz 32111222",
        }),
    )
    tiene_alergias = forms.BooleanField(label="Tiene alergias o una condición alimentaria", required=False)
    alergias = forms.CharField(
        label="¿Cuál?", max_length=30, required=False,
        help_text="En pocas palabras, hasta 30 letras.",
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    forma_pago = forms.ChoiceField(
        label="Cómo va a pagar", choices=Reserva.FORMAS_DE_PAGO, initial=Reserva.TRANSFERENCIA,
        widget=forms.RadioSelect,
    )
    pago = forms.ChoiceField(
        label="¿Ya pagó?", choices=OPCIONES_DE_PAGO, initial="24", widget=forms.RadioSelect,
    )
    monto = forms.DecimalField(
        label="Monto que paga ahora", required=False, min_value=1, max_digits=12, decimal_places=2,
        help_text="Si lo dejás vacío, se toma el total.",
        widget=forms.NumberInput(attrs={"class": "form-control", "min": 1}),
    )
    comprobante = forms.FileField(
        label="Comprobante (foto o PDF)", required=False, validators=[validar_comprobante],
        widget=forms.FileInput(attrs={"class": "form-control"}),
    )
    verificado = forms.BooleanField(
        label="Revisé que la plata entró en la cuenta", required=False,
        help_text="Una captura se puede falsificar: lo que vale es la plata en la cuenta.",
    )

    coincidencias = ()  # para elegir, cuando lo escrito no alcanza para saber quién es

    def __init__(self, *args, personas=1, **kwargs):
        """`personas`: cuántos son. Quien viene solo no tiene acompañantes para cargar."""
        super().__init__(*args, **kwargs)
        self.personas = personas
        if personas == 1:
            del self.fields["acompanantes"]

    @staticmethod
    def desde_respuesta(respuesta):
        """Los datos iniciales del formulario, sacados de lo que contestó el huésped (D-117)."""
        personas = list(respuesta["personas"])
        titular = respuesta
        if not respuesta["nombre"] and personas:  # mandó solo una lista: el primero es el titular
            titular = {**respuesta, **personas.pop(0)}
        return {
            "primera_vez": DatosReservaForm.PRIMERA_VEZ, "nombre": titular["nombre"],
            "documento": titular["documento"], "pais": titular["pais"], "telefono": titular["telefono"],
            "tiene_alergias": bool(titular["alergias"]), "alergias": titular["alergias"],
            "acompanantes": "\n".join(
                [f"{p['nombre']} {p['documento']}".strip() for p in personas] + respuesta["sin_leer"]
            ),
        }

    def clean_documento(self):
        """El documento sin puntos ni espacios, o vacío si todavía no lo mandó."""
        documento = limpiar_documento(self.cleaned_data["documento"])
        if documento:
            validar_documento(documento)
        return documento

    def clean_acompanantes(self):
        """Una lista de {"nombre", "documento"}. Si algo no se entiende, se dice qué renglón es."""
        respuesta = leer_respuesta(self.cleaned_data["acompanantes"])
        if respuesta["sin_leer"]:
            raise ValidationError(
                f"No se entiende «{respuesta['sin_leer'][0]}». Hace falta el nombre y el apellido."
            )
        return respuesta["personas"]

    def _controlar_acompanantes(self, datos):
        """El titular no cuenta como acompañante, y no puede haber más nombres que personas."""
        titular = datos["huesped"].nombre if datos.get("huesped") else datos.get("nombre")
        datos["acompanantes"] = [
            p for p in datos.get("acompanantes") or [] if para_comparar(p["nombre"]) != para_comparar(titular)
        ]
        if len(datos["acompanantes"]) > self.personas - 1:
            self.add_error("acompanantes", (
                f"Son {self.personas} en total: además del titular entran {self.personas - 1} "
                f"y hay {len(datos['acompanantes'])}."
            ))

    def _controlar_huesped_nuevo(self, datos):
        """Primera vez: hacen falta el nombre y un WhatsApp que sirva."""
        datos["huesped"] = None
        datos["nombre"] = " ".join((datos.get("nombre") or "").split())
        if not datos["nombre"]:
            self.add_error("nombre", "Escribí el nombre y apellido.")
        telefono = (datos.get("telefono") or "").strip()
        if not telefono:
            self.add_error("telefono", "Escribí el WhatsApp.")
            return
        try:
            datos["telefono"] = normalizar_telefono(telefono)
        except ValidationError as error:
            self.add_error("telefono", error)

    def _encontrar_huesped(self, datos):
        """Ya vino antes: tiene que quedar una sola persona. Ante la duda se pregunta, no se adivina."""
        texto = (datos.get("buscar") or "").strip()
        if not texto:
            self.add_error("buscar", "Escribí el nombre, el teléfono o el documento.")
            return
        encontrados = Huesped.buscar(texto)
        if datos.get("huesped") in encontrados:
            return
        datos["huesped"] = None
        if len(encontrados) == 1 and para_comparar(texto) in (
            para_comparar(encontrados[0].nombre), para_comparar(encontrados[0].para_elegir),
        ):
            datos["huesped"] = encontrados[0]
        elif not encontrados:
            self.add_error("buscar", "No encontramos a nadie así. Probá con otra parte del nombre, o marcá que es la primera vez.")
        elif len(encontrados) > self.MAXIMO_PARA_ELEGIR:
            self.add_error("buscar", f"Hay {len(encontrados)} personas que coinciden. Escribí también el apellido.")
        else:
            self.coincidencias = encontrados
            self.add_error("buscar", "Elegí abajo quién es y volvé a guardar.")

    def clean(self):
        """Primero quién es (nuevo o conocido); monto y comprobante van solo si ya pagó."""
        datos = super().clean()
        if datos.get("primera_vez") == self.PRIMERA_VEZ:
            self._controlar_huesped_nuevo(datos)
        elif datos.get("primera_vez") == self.YA_VINO:
            self._encontrar_huesped(datos)
        self._controlar_acompanantes(datos)
        if datos.get("tiene_alergias"):
            datos["alergias"] = (datos.get("alergias") or "").strip()
            if not datos["alergias"]:
                self.add_error("alergias", "Contanos cuál, en pocas palabras.")
        else:
            datos["alergias"] = ""
        if datos.get("pago") != self.AHORA:
            if datos.get("monto"):
                self.add_error("monto", "El monto va solo si ya pagó. Si le guardás el lugar, dejalo vacío.")
            if datos.get("comprobante"):
                self.add_error("comprobante", "El comprobante va solo si ya pagó.")
        elif datos.get("forma_pago") == Reserva.TRANSFERENCIA and not datos.get("verificado"):
            self.add_error("verificado", "Tildá que revisaste que la plata entró en la cuenta.")
        return datos


class PagoForm(forms.Form):
    """Registrar un pago de una reserva."""

    monto = forms.DecimalField(
        label="Cuánto paga", min_value=1, max_digits=12, decimal_places=2,
        widget=forms.NumberInput(attrs={"class": "form-control", "min": 1}),
    )
    medio = forms.ChoiceField(
        label="Cómo paga", choices=Reserva.FORMAS_DE_PAGO, widget=forms.Select(attrs={"class": "form-select"}),
    )
    comprobante = forms.FileField(
        label="Comprobante (foto o PDF)", required=False, validators=[validar_comprobante],
        widget=forms.FileInput(attrs={"class": "form-control"}),
    )
    verificado = forms.BooleanField(
        label="Revisé que la plata entró en la cuenta", required=False,
        help_text="Una captura se puede falsificar: lo que vale es la plata en la cuenta.",
    )

    def __init__(self, *args, reserva, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["monto"].initial = int(reserva.saldo)
        self.fields["medio"].initial = reserva.forma_pago

    def clean(self):
        """Una transferencia se registra recién cuando se vio la plata en la cuenta (D-92)."""
        datos = super().clean()
        if datos.get("medio") == Reserva.TRANSFERENCIA and not datos.get("verificado"):
            self.add_error("verificado", "Tildá que revisaste que la plata entró en la cuenta.")
        return datos


class DevolucionForm(forms.Form):
    """Devolver plata de una reserva."""

    monto = forms.DecimalField(
        label="Cuánto se devuelve", min_value=1, max_digits=12, decimal_places=2,
        widget=forms.NumberInput(attrs={"class": "form-control", "min": 1}),
    )
    medio = forms.ChoiceField(
        label="Cómo se devuelve", choices=Reserva.FORMAS_DE_PAGO,
        widget=forms.Select(attrs={"class": "form-select"}),
    )


class DescuentoForm(forms.Form):
    """Descuento del Dueño sobre el total de una reserva."""

    monto = forms.DecimalField(
        label="Cuánto le descontás", min_value=0, max_digits=12, decimal_places=2,
        help_text="En pesos, sobre el total. Con 0 se saca el descuento.",
        widget=forms.NumberInput(attrs={"class": "form-control", "min": 0}),
    )


class RecuperarForm(forms.Form):
    """Elegir cuánto tiempo más se guarda el lugar de una reserva vencida."""

    horas = forms.TypedChoiceField(
        label="Guardar el lugar", choices=OPCIONES_DE_PLAZO, coerce=int, initial=24,
        widget=forms.RadioSelect,
    )


class MarcaForm(forms.Form):
    """Marcar una habitación: lista, para limpiar o en mantenimiento hasta un día."""

    marca = forms.ChoiceField(
        label="Estado de la habitación", required=False, widget=forms.RadioSelect,
        choices=[("", "Está lista")] + Habitacion.EXCEPCIONES,
    )
    hasta = forms.DateField(
        label="Hasta qué día (inclusive)", required=False, widget=CAMPO_FECHA,
        help_text="Solo para mantenimiento.",
    )

    def clean(self):
        datos = super().clean()
        if datos.get("marca") == Habitacion.MANTENIMIENTO and not datos.get("hasta"):
            self.add_error("hasta", "Indicá hasta qué día está en mantenimiento.")
        return datos

    @property
    def marca_en_palabras(self):
        """Lo que se eligió, para preguntar "¿estás seguro?"."""
        return dict(self.fields["marca"].choices)[self.cleaned_data["marca"]].lower()


class PedidoForm(forms.Form):
    """Pedido público de una habitación. Las fechas y la habitación vienen de la dirección, no del formulario."""

    nombre = forms.CharField(
        label="Nombre y apellido", max_length=100,
        widget=forms.TextInput(attrs={"class": "form-control", "autocomplete": "name"}),
    )
    telefono = forms.CharField(
        label="WhatsApp", max_length=25,
        help_text="Con código de área, por ejemplo 294 412 3456. Te respondemos por ahí.",
        widget=forms.TextInput(attrs={"class": "form-control", "inputmode": "tel", "autocomplete": "tel"}),
    )
    forma_pago = forms.ChoiceField(
        label="Cómo pensás pagar", choices=Reserva.FORMAS_DE_PAGO, initial=Reserva.TRANSFERENCIA,
        widget=forms.RadioSelect,
    )
    alergias = forms.CharField(
        label="Alergias o condición alimentaria", max_length=30, required=False,
        help_text="Si tenés, en pocas palabras (hasta 30 letras).",
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    mensaje = forms.CharField(
        label="¿Querés contarnos algo?", max_length=200, required=False,
        widget=forms.Textarea(attrs={"class": "form-control", "rows": 3}),
    )
    # Campo trampa: está escondido con CSS y una persona lo deja vacío; un robot suele completarlo.
    sitio_web = forms.CharField(
        required=False, label="No completar este campo",
        widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}),
    )

    def clean_telefono(self):
        """Deja el teléfono listo para WhatsApp o explica cómo escribirlo."""
        return normalizar_telefono(self.cleaned_data["telefono"])


class AceptarPedidoForm(forms.Form):
    """El personal acepta un pedido: elige la habitación (entre las libres) y por cuánto guarda el lugar."""

    habitacion = forms.ModelChoiceField(
        queryset=Habitacion.objects.none(), label="Habitación", empty_label=None,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    horas = forms.TypedChoiceField(
        label="Guardar el lugar", choices=OPCIONES_DE_PLAZO, coerce=int, initial=24,
        widget=forms.RadioSelect,
    )

    def __init__(self, *args, pedido, **kwargs):
        super().__init__(*args, **kwargs)
        try:
            libres = [r["habitacion"].pk for r in habitaciones_disponibles(pedido.ingreso, pedido.egreso, pedido.personas)]
        except ValidationError:  # por ejemplo, la fecha de ingreso ya pasó
            libres = []
        self.sigue_libre = pedido.habitacion_id in libres
        self.fields["habitacion"].queryset = Habitacion.objects.filter(pk__in=libres).order_by("numero")
        self.fields["habitacion"].initial = pedido.habitacion_id if self.sigue_libre else None


class MoverReservaForm(forms.Form):
    """Cambiar fechas, personas o habitación de una reserva. Si ya llegó, el ingreso queda fijo."""

    ingreso = forms.DateField(label="Llegada", widget=CAMPO_FECHA)
    egreso = forms.DateField(label="Salida", widget=CAMPO_FECHA)
    personas = forms.IntegerField(
        label="Personas", min_value=1, max_value=24,
        widget=forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 24}),
    )
    habitacion = forms.ModelChoiceField(
        queryset=Habitacion.objects.none(), label="Habitación", empty_label=None,
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, reserva, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["habitacion"].queryset = (
            Habitacion.objects.filter(Q(activo=True) | Q(pk=reserva.habitacion_id)).order_by("numero")
        )
        self.initial = {
            "ingreso": reserva.ingreso, "egreso": reserva.egreso,
            "personas": reserva.personas, "habitacion": reserva.habitacion_id,
        }
        if reserva.llegada:  # ya llegó: el campo se muestra pero no se puede cambiar
            self.fields["ingreso"].disabled = True


class ResenaForm(forms.ModelForm):
    """Opinión del huésped sobre su estadía: puntaje de 5 a 1, nombre y comentario."""

    puntaje = forms.TypedChoiceField(
        label="¿Cómo fue tu estadía?", coerce=int,
        choices=[(5, "5 · Excelente"), (4, "4 · Muy buena"), (3, "3 · Buena"), (2, "2 · Regular"), (1, "1 · Mala")],
        widget=forms.RadioSelect,
    )

    class Meta:
        model = Resena
        fields = ["puntaje", "nombre", "texto"]
        labels = {"nombre": "Cómo querés que te nombremos", "texto": "Tu opinión"}
        widgets = {
            "nombre": forms.TextInput(attrs={"class": "form-control"}),
            "texto": forms.Textarea(attrs={"class": "form-control", "rows": 4, "maxlength": 600}),
        }


class RevisionForm(forms.Form):
    """El dueño decide si una opinión se publica o se oculta."""

    estado = forms.ChoiceField(
        label="¿Qué hacemos con esta opinión?",
        choices=[(Resena.PUBLICADA, "Publicarla"), (Resena.OCULTA, "Ocultarla")],
        widget=forms.RadioSelect,
    )
