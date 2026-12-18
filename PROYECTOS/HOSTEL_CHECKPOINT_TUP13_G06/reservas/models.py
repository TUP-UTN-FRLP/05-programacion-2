"""Modelos de reservas: Evento, Reserva, Acompanante, Pago, Pedido y Resena (D-78 a D-82, D-90 a D-96, D-116)."""
import os
import secrets
import uuid
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.functional import cached_property

from config.almacenamiento import AlmacenamientoPrivado
from habitaciones.models import Habitacion
from habitaciones.precios import en_pesos
from huespedes.models import Huesped
from huespedes.validaciones import (
    limpiar_documento, normalizar_telefono, telefono_legible, validar_documento,
)

from .validaciones import validar_comprobante, validar_monto_positivo


class Evento(models.Model):
    """Un cumpleaños, un viaje de egresados: mucha gente, varias habitaciones y una sola persona a cargo (D-116).

    Cada habitación es una Reserva común a nombre del titular. El evento solo las junta: no guarda
    ni el total ni el estado, porque salen de sus reservas.
    """

    nombre = models.CharField("nombre del evento", max_length=80, help_text="Por ejemplo: Cumpleaños de 50 de Ana.")
    titular = models.ForeignKey(
        Huesped, on_delete=models.PROTECT, related_name="eventos", help_text="A nombre de quién está.",
    )
    ingreso = models.DateField()
    egreso = models.DateField()
    personas = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(2, "Un evento es para 2 personas o más.")],
    )
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "evento"
        verbose_name_plural = "eventos"
        ordering = ["-ingreso", "-pk"]

    def __str__(self):
        return f"{self.nombre} · {self.personas} personas · {self.ingreso:%d/%m/%Y} al {self.egreso:%d/%m/%Y}"

    def clean(self):
        """El nombre con texto y, al crearlo, las mismas reglas de fechas que una reserva."""
        errores = {}
        self.nombre = " ".join((self.nombre or "").split())
        if not self.nombre:
            errores["nombre"] = "Ponele un nombre al evento."
        if self.pk is None and self.ingreso and self.egreso:
            try:
                Reserva(ingreso=self.ingreso, egreso=self.egreso).clean()
            except ValidationError as error:
                errores.update(error.message_dict)
        if errores:
            raise ValidationError(errores)

    def get_absolute_url(self):
        return reverse("reservas:detalle_evento", args=[self.pk])

    @property
    def noches(self):
        return (self.egreso - self.ingreso).days

    @cached_property
    def todas(self):
        """Todas las reservas del evento, en el orden en que se cargaron (se leen una sola vez)."""
        return list(
            self.reservas.select_related("habitacion", "huesped").prefetch_related("pagos", "acompanantes")
            .order_by("pk")
        )

    @property
    def activas(self):
        """Las reservas del evento que no se cancelaron."""
        return [r for r in self.todas if r.estado != Reserva.CANCELADA]

    @property
    def total(self):
        return sum((r.total for r in self.activas), Decimal("0"))

    @property
    def pagado(self):
        """Lo cobrado. Si se canceló todo, muestra lo que quedó por devolver."""
        return sum((r.pagado for r in self.activas or self.todas), Decimal("0"))

    @property
    def saldo(self):
        return sum((r.saldo for r in self.activas), Decimal("0"))

    @property
    def forma_pago(self):
        """Cómo dijo que iba a pagar (la de su primera reserva)."""
        return self.todas[0].forma_pago if self.todas else Reserva.TRANSFERENCIA

    @property
    def vence_en(self):
        """Hasta cuándo se guarda el lugar, si espera el pago."""
        plazos = [r.vence_en for r in self.activas if r.estado == Reserva.PENDIENTE]
        return min(plazos) if plazos else None

    @property
    def estado(self):
        """En una palabra, según sus reservas: cancelada, vencida, pendiente, terminada o confirmada."""
        if not self.activas:
            return "cancelada"
        if any(r.vencida for r in self.activas):
            return "vencida"
        if any(r.estado == Reserva.PENDIENTE for r in self.activas):
            return "pendiente"
        return "terminada" if self.egreso < timezone.localdate() else "confirmada"

    @property
    def puede_cancelarse(self):
        """True si queda algo para cancelar y todavía no llegó nadie."""
        return bool(self.activas) and all(r.puede_cancelarse for r in self.activas)

    @property
    def nombres_cargados(self):
        """Cuántas personas tienen su nombre, contando al titular."""
        return 1 + sum(len(r.acompanantes.all()) for r in self.activas)


class Reserva(models.Model):
    """Operación que une a un huésped con una habitación entre dos fechas."""

    PENDIENTE = "pendiente"
    CONFIRMADA = "confirmada"
    CANCELADA = "cancelada"
    ESTADOS = [
        (PENDIENTE, "Esperando el pago"),
        (CONFIRMADA, "Confirmada"),
        (CANCELADA, "Cancelada"),
    ]
    EFECTIVO = "efectivo"
    TRANSFERENCIA = "transferencia"
    FORMAS_DE_PAGO = [
        (EFECTIVO, "Efectivo"),
        (TRANSFERENCIA, "Transferencia"),
    ]
    ESTADIA_MAXIMA_NOCHES = 30      # RV-09: tope de una estadía
    ANTICIPACION_MAXIMA_DIAS = 365  # RV-09: hasta cuánto antes se puede reservar

    huesped = models.ForeignKey(
        Huesped, on_delete=models.PROTECT, related_name="reservas", verbose_name="huésped"
    )
    habitacion = models.ForeignKey(
        Habitacion, on_delete=models.PROTECT, related_name="reservas", verbose_name="habitación"
    )
    evento = models.ForeignKey(
        Evento, on_delete=models.PROTECT, null=True, blank=True, related_name="reservas",
    )
    ingreso = models.DateField()
    egreso = models.DateField()
    personas = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    forma_pago = models.CharField(
        "forma de pago", max_length=14, choices=FORMAS_DE_PAGO, default=TRANSFERENCIA,
    )
    # Suma de las noches; `total` es lo que paga: lo mismo, salvo que el Dueño haya hecho un descuento (D-109).
    total_lista = models.DecimalField(
        "total sin descuento", max_digits=12, decimal_places=2, editable=False, default=0,
    )
    total = models.DecimalField(max_digits=12, decimal_places=2, editable=False)
    estado = models.CharField(max_length=12, choices=ESTADOS, default=CONFIRMADA)
    vence_en = models.DateTimeField("el lugar se guarda hasta", null=True, blank=True)
    # Marcas de recepción (D-93): solo adelantan lo que el panel calcula por horario.
    llegada = models.DateTimeField("llegó", null=True, blank=True, editable=False)
    salida = models.DateTimeField("se fue", null=True, blank=True, editable=False)
    # Ya se vio que venció y se revisó si su huésped queda de baja (D-118): así se hace una sola vez.
    vencimiento_revisado = models.BooleanField(default=False, editable=False)
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "reserva"
        verbose_name_plural = "reservas"
        ordering = ["-ingreso"]
        permissions = [("hacer_descuento", "Puede hacer descuentos")]

    def __str__(self):
        return (
            f"{self.huesped.nombre} · Habitación {self.habitacion.numero} · "
            f"{self.ingreso:%d/%m/%Y} al {self.egreso:%d/%m/%Y}"
        )

    def clean(self):
        """Valida lo que la reserva puede saber de sí misma (RN-01, RV-07, RV-09, D-05, D-78)."""
        errores = {}
        if self.ingreso and self.egreso and self.egreso <= self.ingreso:
            errores["egreso"] = "El egreso tiene que ser posterior al ingreso."
        elif (
            self.ingreso and self.egreso
            and (self.egreso - self.ingreso).days > self.ESTADIA_MAXIMA_NOCHES
        ):
            errores["egreso"] = f"La estadía máxima es de {self.ESTADIA_MAXIMA_NOCHES} noches."
        if self.estado == self.PENDIENTE:
            if not self.vence_en:
                errores["vence_en"] = "Una reserva que espera el pago necesita un plazo."
        else:
            self.vence_en = None
        if self.salida and not self.llegada:
            errores["salida"] = "No se puede registrar la salida de quien no llegó."
        elif self.salida and self.llegada and self.salida < self.llegada:
            errores["salida"] = "La salida no puede ser anterior a la llegada."
        if self.pk is None:  # solo al crear: una reserva vieja sigue siendo válida
            hoy = timezone.localdate()
            if self.ingreso and self.ingreso < hoy:
                errores["ingreso"] = "La fecha de ingreso no puede estar en el pasado."
            elif self.ingreso and self.ingreso > hoy + timedelta(days=self.ANTICIPACION_MAXIMA_DIAS):
                errores["ingreso"] = "Se puede reservar con hasta un año de anticipación."
            if self.huesped_id and not self.huesped.activo:
                errores["huesped"] = "El huésped está de baja: reactivalo para reservar."
            if self.habitacion_id and not self.habitacion.activo:
                errores["habitacion"] = "La habitación está dada de baja: reactivala para reservar."
        if errores:
            raise ValidationError(errores)

    @property
    def noches(self):
        """Cantidad de noches de la estadía."""
        return (self.egreso - self.ingreso).days

    @property
    def vencida(self):
        """True si esperaba el pago y el plazo ya pasó."""
        return (
            self.estado == self.PENDIENTE
            and self.vence_en is not None
            and self.vence_en <= timezone.now()
        )

    @property
    def duerme_el_titular(self):
        """True si el titular ocupa un lugar acá. En un evento, es en la primera habitación."""
        return self.evento_id is None or self.evento.activas[:1] == [self]

    @property
    def lugares_para_acompanantes(self):
        """Cuántos nombres van en esta habitación, además del titular."""
        return self.personas - (1 if self.duerme_el_titular else 0)

    @property
    def nombres_que_faltan(self):
        """Cuántos acompañantes falta cargar."""
        return max(self.lugares_para_acompanantes - len(self.acompanantes.all()), 0)

    @property
    def guarda_lugar(self):
        """True si bloquea la habitación: confirmada, o pendiente con plazo vigente."""
        return self.estado == self.CONFIRMADA or (
            self.estado == self.PENDIENTE and not self.vencida
        )

    @property
    def pagado(self):
        """Lo cobrado menos lo devuelto."""
        if self.pk is None:
            return Decimal("0")
        suma = Decimal("0")
        for pago in self.pagos.all():  # .all() permite usar prefetch_related("pagos")
            suma += pago.monto if pago.tipo == Pago.COBRO else -pago.monto
        return suma

    @property
    def a_favor(self):
        """Plata cobrada de más (por ejemplo, si se acortó la estadía): nunca menor que 0."""
        return max(self.pagado - self.total, Decimal("0"))

    @property
    def saldo(self):
        """Lo que falta cobrar (nunca menor que 0)."""
        return max(self.total - self.pagado, Decimal("0"))

    @property
    def descuento(self):
        """Cuánto descontó el Dueño del total (0 si no hizo ningún descuento)."""
        return max(self.total_lista - self.total, Decimal("0"))

    @property
    def etapa(self):
        """Etapa calculada a partir del estado y las fechas (no se guarda)."""
        if self.estado == self.CANCELADA:
            return "Cancelada"
        if self.estado == self.PENDIENTE:
            return "Venció el plazo" if self.vencida else "Esperando el pago"
        if self.salida:
            return "Finalizada"
        if self.llegada:
            return "En curso"
        hoy = timezone.localdate()
        if hoy < self.ingreso:
            return "Próxima"
        if hoy < self.egreso:
            return "En curso"
        return "Finalizada"

    @property
    def termino(self):
        """True si la estadía ya terminó: confirmada y con la salida registrada o con el egreso vencido."""
        return self.estado == self.CONFIRMADA and (
            self.salida is not None or self.egreso < timezone.localdate()
        )

    @property
    def puede_cancelarse(self):
        """True si está pendiente o confirmada, el huésped no llegó y todavía no terminó."""
        return (
            self.estado in (self.PENDIENTE, self.CONFIRMADA)
            and self.llegada is None
            and timezone.localdate() < self.egreso
        )

    @property
    def puede_llegar(self):
        """True si está confirmada, sin llegada registrada, y hoy cae dentro de la estadía."""
        return (
            self.estado == self.CONFIRMADA
            and self.llegada is None
            and self.ingreso <= timezone.localdate() < self.egreso
        )

    @property
    def puede_salir(self):
        """True si el huésped llegó y todavía no se registró su salida."""
        return self.llegada is not None and self.salida is None

    @property
    def puede_moverse(self):
        """True si se pueden cambiar fechas o habitación: guarda lugar, no se fue y no terminó."""
        return (
            (self.estado == self.CONFIRMADA or (self.estado == self.PENDIENTE and not self.vencida))
            and self.salida is None
            and timezone.localdate() < self.egreso
        )

    @property
    def puede_cobrarse(self):
        """True si no está cancelada y todavía falta cobrar algo."""
        return self.estado != self.CANCELADA and self.saldo > 0

    def cancelar(self):
        """Baja lógica: pasa el estado a cancelada y conserva el historial."""
        if not self.puede_cancelarse:
            raise ValidationError("Esta reserva ya no se puede cancelar: está cancelada, ya terminó o el huésped ya llegó.")
        self.estado = self.CANCELADA
        self.full_clean()
        self.save()

    def get_absolute_url(self):
        return reverse("reservas:detalle_reserva", args=[self.pk])


class Acompanante(models.Model):
    """Alguien que se aloja con el titular: nombre, apellido y, si lo mandó, su documento (D-117)."""

    reserva = models.ForeignKey(Reserva, on_delete=models.PROTECT, related_name="acompanantes")
    nombre = models.CharField("nombre y apellido", max_length=100)
    documento = models.CharField(
        "documento", max_length=15, blank=True, validators=[validar_documento],
        help_text="DNI o pasaporte. Si no lo tenés, se puede completar cuando llega.",
    )

    class Meta:
        verbose_name = "acompañante"
        verbose_name_plural = "acompañantes"
        ordering = ["pk"]

    def __str__(self):
        return f"{self.nombre} · reserva #{self.reserva_id}"

    def clean_fields(self, exclude=None):
        """Deja el documento sin puntos ni espacios antes de validarlo."""
        self.documento = limpiar_documento(self.documento)
        super().clean_fields(exclude=exclude)

    def clean(self):
        """Nombre y apellido, y que haya lugar en la reserva."""
        self.nombre = " ".join((self.nombre or "").split())
        if len(self.nombre.split()) < 2:
            raise ValidationError({"nombre": "Escribí el nombre y el apellido."})
        if self.reserva_id:
            otros = Acompanante.objects.filter(reserva_id=self.reserva_id).exclude(pk=self.pk).count()
            if otros >= self.reserva.lugares_para_acompanantes:
                raise ValidationError(
                    f"En la habitación {self.reserva.habitacion.numero} ya están los nombres de todos "
                    f"({self.reserva.personas} {'persona' if self.reserva.personas == 1 else 'personas'})."
                )


def ruta_comprobante(instancia, nombre_archivo):
    """Guarda el comprobante con un nombre al azar: nadie puede adivinar la dirección."""
    extension = os.path.splitext(nombre_archivo)[1].lower()
    return f"comprobantes/{uuid.uuid4().hex}{extension}"


class Pago(models.Model):
    """Un cobro o una devolución de dinero de una reserva."""

    COBRO = "cobro"
    DEVOLUCION = "devolucion"
    TIPOS = [(COBRO, "Pago"), (DEVOLUCION, "Devolución")]

    reserva = models.ForeignKey(Reserva, on_delete=models.PROTECT, related_name="pagos")
    tipo = models.CharField(max_length=12, choices=TIPOS, default=COBRO)
    medio = models.CharField(max_length=14, choices=Reserva.FORMAS_DE_PAGO)
    monto = models.DecimalField(max_digits=12, decimal_places=2, validators=[validar_monto_positivo])
    fecha = models.DateField(default=timezone.localdate)
    comprobante = models.FileField(
        upload_to=ruta_comprobante, storage=AlmacenamientoPrivado(),
        validators=[validar_comprobante], blank=True,
    )
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "pago"
        verbose_name_plural = "pagos"
        ordering = ["creado"]

    def __str__(self):
        return f"{self.get_tipo_display()} de {en_pesos(self.monto)} · {self.reserva.huesped.nombre} · reserva #{self.reserva_id}"

    def clean(self):
        """Una reserva que espera el pago no tiene pagos: el primero la confirma."""
        if self.reserva_id and self.reserva.estado == Reserva.PENDIENTE:
            raise ValidationError({"reserva": "Una reserva que espera el pago todavía no puede tener pagos."})


def codigo_de_pedido():
    """Código secreto del pedido: es lo único que permite ver su estado sin login."""
    return secrets.token_urlsafe(16)


class Pedido(models.Model):
    """Pedido de un visitante. No es una reserva: no ocupa lugar hasta que el personal lo acepta (D-91)."""

    NUEVO = "nuevo"
    ACEPTADO = "aceptado"
    RECHAZADO = "rechazado"
    ESTADOS = [(NUEVO, "Sin responder"), (ACEPTADO, "Aceptado"), (RECHAZADO, "Sin lugar")]

    nombre = models.CharField("nombre y apellido", max_length=100)
    telefono = models.CharField("WhatsApp", max_length=25)
    habitacion = models.ForeignKey(
        Habitacion, on_delete=models.PROTECT, related_name="pedidos", verbose_name="habitación"
    )
    ingreso = models.DateField()
    egreso = models.DateField()
    personas = models.PositiveSmallIntegerField(default=1, validators=[MinValueValidator(1)])
    forma_pago = models.CharField(
        "forma de pago", max_length=14, choices=Reserva.FORMAS_DE_PAGO, default=Reserva.TRANSFERENCIA,
    )
    alergias = models.CharField("alergias", max_length=30, blank=True)
    mensaje = models.CharField(max_length=200, blank=True)
    # Informativo: lo que el visitante vio al pedir. El total de la reserva se calcula al aceptar.
    total_visto = models.DecimalField(max_digits=12, decimal_places=2, default=0, editable=False)
    estado = models.CharField(max_length=10, choices=ESTADOS, default=NUEVO)
    reserva = models.OneToOneField(
        Reserva, on_delete=models.PROTECT, null=True, blank=True, related_name="pedido",
    )
    codigo = models.CharField(max_length=32, unique=True, default=codigo_de_pedido, editable=False)
    creado = models.DateTimeField(auto_now_add=True)
    respondido = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "pedido"
        verbose_name_plural = "pedidos"
        ordering = ["creado"]

    def __str__(self):
        return f"Pedido de {self.nombre} · Habitación {self.habitacion.numero} · {self.ingreso:%d/%m/%Y}"

    def clean(self):
        """Valida el nombre, el teléfono, las fechas y que "aceptado" y "tiene reserva" vayan juntos."""
        errores = {}
        self.nombre = " ".join((self.nombre or "").split())
        if not self.nombre:
            errores["nombre"] = "Escribí tu nombre y apellido."
        try:
            self.telefono = normalizar_telefono(self.telefono)
        except ValidationError as error:
            errores["telefono"] = error.messages
        if self.ingreso and self.egreso:
            if self.pk is None:  # al crear, las mismas reglas de fechas que una reserva
                try:
                    Reserva(ingreso=self.ingreso, egreso=self.egreso).clean()
                except ValidationError as error:
                    errores.update(error.message_dict)
                if self.habitacion_id and not self.habitacion.activo:
                    errores["habitacion"] = "Esa habitación no está disponible."
            elif self.egreso <= self.ingreso:
                errores["egreso"] = "El egreso tiene que ser posterior al ingreso."
        if (self.estado == self.ACEPTADO) != (self.reserva_id is not None):
            errores["reserva"] = "Un pedido aceptado tiene reserva, y uno sin aceptar no."
        if errores:
            raise ValidationError(errores)

    @property
    def noches(self):
        """Cantidad de noches pedidas."""
        return (self.egreso - self.ingreso).days

    @property
    def telefono_para_mostrar(self):
        """El teléfono con espacios, para leerlo."""
        return telefono_legible(self.telefono)

    @property
    def paso_la_fecha(self):
        """True si nadie lo respondió y la fecha de ingreso ya pasó."""
        return self.estado == self.NUEVO and self.ingreso < timezone.localdate()

    def get_absolute_url(self):
        """Página del cliente para seguir su pedido (se llega con el código secreto)."""
        return reverse("reservas:estado_pedido", args=[self.codigo])


class Resena(models.Model):
    """Opinión de un huésped sobre una estadía terminada. Una sola por reserva (D-96)."""

    NUEVA = "nueva"
    PUBLICADA = "publicada"
    OCULTA = "oculta"
    ESTADOS = [(NUEVA, "Sin revisar"), (PUBLICADA, "Publicada"), (OCULTA, "Oculta")]

    reserva = models.OneToOneField(Reserva, on_delete=models.PROTECT, related_name="resena")
    nombre = models.CharField(max_length=60)
    puntaje = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)],
    )
    texto = models.CharField(max_length=600)
    estado = models.CharField(max_length=10, choices=ESTADOS, default=NUEVA)
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "opinión"
        verbose_name_plural = "opiniones"
        ordering = ["-creada"]

    def __str__(self):
        return f"Opinión de {self.nombre} · {self.puntaje} de 5"

    def clean(self):
        """Nombre y texto con contenido, y una estadía que ya terminó."""
        errores = {}
        self.nombre = " ".join((self.nombre or "").split())
        self.texto = (self.texto or "").strip()
        if not self.nombre:
            errores["nombre"] = "Escribí tu nombre."
        if not self.texto:
            errores["texto"] = "Contanos cómo fue tu estadía."
        if self.reserva_id and not self.reserva.termino:
            errores["reserva"] = "Solo se puede opinar cuando la estadía terminó."
        if errores:
            raise ValidationError(errores)
