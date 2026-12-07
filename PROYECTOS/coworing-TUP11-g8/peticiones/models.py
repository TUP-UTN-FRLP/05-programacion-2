"""
Modelo de Peticiones y Consultas (`Peticion`) para el espacio de coworking.

Los Usuarios Comunes (Nivel 1) generan peticiones desde su panel personal.
Los Administradores (Nivel 2) y Superadministradores (Nivel 3) las evalúan
desde el Dashboard Administrativo pudiendo Aceptarlas o Denegarlas.
"""

from datetime import datetime, timedelta
from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import (
    MaxLengthValidator,
    MaxValueValidator,
    MinLengthValidator,
    MinValueValidator,
)
from django.db import models
from django.utils import timezone
from base.models import ConfiguracionEmpresa
from espacios.models import EspacioTrabajo
from .validadores import (
    validador_asunto_peticion,
    validar_cupo_espacio,
    validar_evaluador_autorizado,
    validar_horario_dentro_de_atencion,
)


class Peticion(models.Model):
    """
    Representa una petición o consulta formal generada por un Usuario Común
    y gestionada por un Administrador (Nivel 2) o Superadministrador (Nivel 3).
    """

    class TipoPeticion(models.TextChoices):
        """
        Regla 6 de cátedra: sin categorías de petición. Una petición es una
        reserva directa de un espacio o una consulta general a la administración.
        """

        RESERVA_ESPACIO = 'RESERVA_ESPACIO', 'Reserva de espacio'
        CONSULTA_GENERAL = 'CONSULTA_GENERAL', 'Consulta'

    class EstadoPeticion(models.TextChoices):
        """Estados del ciclo de vida de la petición."""

        PENDIENTE = 'PENDIENTE', 'Pendiente de Revisión'
        ACEPTADA = 'ACEPTADA', 'Aceptada'
        DENEGADA = 'DENEGADA', 'Denegada'
        CANCELADA = 'CANCELADA', 'Cancelada por el usuario'
        RESPONDIDA = 'RESPONDIDA', 'Respondida'

    solicitante = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='peticiones_realizadas',
        verbose_name='usuario solicitante'
    )
    espacio = models.ForeignKey(
        EspacioTrabajo,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='peticiones_asociadas',
        verbose_name='espacio de interés (opcional)'
    )
    tipo = models.CharField(
        max_length=25,
        choices=TipoPeticion.choices,
        default=TipoPeticion.RESERVA_ESPACIO,
        verbose_name='categoría de petición'
    )
    asunto = models.CharField(
        max_length=120,
        validators=[MinLengthValidator(5), MaxLengthValidator(120), validador_asunto_peticion],
        verbose_name='asunto de la petición'
    )
    descripcion = models.TextField(
        validators=[
            MinLengthValidator(
                15,
                message='Describa su petición o consulta con al menos 15 caracteres.'
            ),
            MaxLengthValidator(1500),
        ],
        verbose_name='detalle de la petición o consulta'
    )
    fecha_solicitada = models.DateField(
        default=timezone.localdate,
        verbose_name='fecha estimada de uso / referencia'
    )
    hora_inicio = models.TimeField(
        null=True,
        blank=True,
        verbose_name='hora de inicio'
    )
    horas = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(1), MaxValueValidator(24)],
        verbose_name='duración (horas)'
    )
    cantidad_personas = models.PositiveSmallIntegerField(
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(150)],
        verbose_name='cantidad de personas'
    )
    estado = models.CharField(
        max_length=15,
        choices=EstadoPeticion.choices,
        default=EstadoPeticion.PENDIENTE,
        verbose_name='estado de resolución'
    )
    evaluado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='peticiones_evaluadas',
        verbose_name='evaluado por (Staff)'
    )
    observacion_resolucion = models.CharField(
        max_length=300,
        blank=True,
        validators=[MaxLengthValidator(300)],
        verbose_name='observación o motivo de resolución'
    )
    respuesta = models.TextField(
        blank=True,
        validators=[MaxLengthValidator(1500)],
        verbose_name='respuesta de la administración a la consulta'
    )
    fecha_creacion = models.DateTimeField(
        auto_now_add=True,
        verbose_name='fecha de envío'
    )
    fecha_resolucion = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='fecha de dictamen administrativo'
    )

    class Meta:
        verbose_name = 'petición de coworking'
        verbose_name_plural = 'peticiones de coworking'
        ordering = ['-fecha_creacion']

    @property
    def es_reserva_con_horario(self):
        """True si la petición ocupa un espacio en una franja horaria concreta."""
        return bool(self.espacio_id and self.hora_inicio and self.horas)

    @property
    def hora_fin(self):
        """
        Hora de finalización de la reserva, o None si no tiene horario
        o si la franja termina después de la medianoche.
        """
        if not (self.hora_inicio and self.horas and self.fecha_solicitada):
            return None
        inicio = datetime.combine(self.fecha_solicitada, self.hora_inicio)
        fin = inicio + timedelta(hours=self.horas)
        if fin.date() != self.fecha_solicitada:
            return None
        return fin.time()

    @property
    def esta_vencida(self):
        """True si es una reserva con horario cuyo inicio ya pasó."""
        if not self.es_reserva_con_horario:
            return False
        ahora = timezone.localtime()
        if self.fecha_solicitada != ahora.date():
            return self.fecha_solicitada < ahora.date()
        return self.hora_inicio <= ahora.time()

    @property
    def precio_estimado(self):
        """Tarifa por hora del espacio multiplicada por la duración reservada."""
        if self.espacio_id and self.horas:
            return self.espacio.tarifa_hora * Decimal(self.horas)
        return None

    def se_superpone_con(self, otra):
        """Indica si dos reservas del mismo espacio y día comparten alguna franja horaria."""
        if not (self.es_reserva_con_horario and otra.es_reserva_con_horario):
            return False
        if self.espacio_id != otra.espacio_id or self.fecha_solicitada != otra.fecha_solicitada:
            return False
        fin_propio = self.hora_fin or datetime.max.time()
        fin_otra = otra.hora_fin or datetime.max.time()
        return self.hora_inicio < fin_otra and otra.hora_inicio < fin_propio

    def reservas_superpuestas(self):
        """Reservas ACEPTADAS del mismo espacio y día que se pisan con esta."""
        if not self.es_reserva_con_horario:
            return []
        candidatas = Peticion.objects.filter(
            espacio_id=self.espacio_id,
            fecha_solicitada=self.fecha_solicitada,
            estado=self.EstadoPeticion.ACEPTADA,
            hora_inicio__isnull=False,
            horas__isnull=False,
        ).exclude(pk=self.pk).select_related('espacio')
        return [otra for otra in candidatas if self.se_superpone_con(otra)]

    @classmethod
    def reservas_futuras_activas(cls, **filtros):
        """Reservas con horario, aceptadas o pendientes, de hoy en adelante."""
        return cls.objects.filter(
            tipo=cls.TipoPeticion.RESERVA_ESPACIO,
            estado__in=(cls.EstadoPeticion.ACEPTADA, cls.EstadoPeticion.PENDIENTE),
            fecha_solicitada__gte=timezone.localdate(),
            hora_inicio__isnull=False,
            horas__isnull=False,
            **filtros,
        ).select_related('espacio')

    @classmethod
    def reservas_fuera_de_horario(cls, apertura, cierre):
        """Reservas futuras activas que no entran en el horario de atención indicado."""
        return [
            reserva for reserva in cls.reservas_futuras_activas()
            if reserva.hora_inicio < apertura
            or reserva.hora_fin is None
            or reserva.hora_fin > cierre
        ]

    @classmethod
    def buscar_espacios_libres(cls, fecha, hora_inicio, horas, cantidad_personas):
        """
        Regla 6 de cátedra: a partir de la fecha, el horario y la cantidad de
        personas, devuelve los espacios habilitados con capacidad suficiente que
        no tienen una reserva ACEPTADA superpuesta en esa franja.

        Retorna una lista de diccionarios con el espacio, el precio estimado y
        cuántas solicitudes pendientes compiten por la misma franja.
        """
        espacios = list(EspacioTrabajo.objects.filter(
            disponible=True,
            capacidad__gte=cantidad_personas,
        ).order_by('capacidad', 'tarifa_hora', 'codigo'))

        # Una sola consulta con todas las reservas activas del día (evita N+1)
        reservas_del_dia = cls.objects.filter(
            espacio__in=espacios,
            fecha_solicitada=fecha,
            estado__in=(cls.EstadoPeticion.ACEPTADA, cls.EstadoPeticion.PENDIENTE),
            hora_inicio__isnull=False,
            horas__isnull=False,
        )
        por_espacio = {}
        for reserva in reservas_del_dia:
            por_espacio.setdefault(reserva.espacio_id, []).append(reserva)

        resultados = []
        for espacio in espacios:
            buscada = cls(
                espacio=espacio,
                fecha_solicitada=fecha,
                hora_inicio=hora_inicio,
                horas=horas,
            )
            superpuestas = [r for r in por_espacio.get(espacio.pk, []) if buscada.se_superpone_con(r)]
            if any(r.estado == cls.EstadoPeticion.ACEPTADA for r in superpuestas):
                continue
            resultados.append({
                'espacio': espacio,
                'precio_estimado': espacio.tarifa_hora * Decimal(horas),
                'pendientes': len(superpuestas),
            })
        return resultados

    def _validar_reserva(self):
        """Reglas de negocio propias de las reservas de espacios con horario."""
        errores = {}

        if (
            self._state.adding
            and self.tipo == self.TipoPeticion.RESERVA_ESPACIO
            and self.espacio_id
        ):
            if not self.hora_inicio:
                errores['hora_inicio'] = 'Indique la hora de inicio de la reserva.'
            if not self.horas:
                errores['horas'] = 'Indique la duración de la reserva en horas.'
            if errores:
                raise ValidationError(errores)

        if bool(self.hora_inicio) != bool(self.horas):
            raise ValidationError(
                'La hora de inicio y la duración deben indicarse juntas.'
            )

        if not self.es_reserva_con_horario:
            return

        if self._state.adding:
            ahora = timezone.localtime()
            if self.fecha_solicitada < ahora.date():
                raise ValidationError({
                    'fecha_solicitada': 'La fecha de la reserva no puede ser anterior a hoy.'
                })
            if self.fecha_solicitada == ahora.date() and self.hora_inicio < ahora.time():
                raise ValidationError({
                    'hora_inicio': 'La hora de inicio ya pasó para el día de hoy.'
                })

        if self.estado in (self.EstadoPeticion.PENDIENTE, self.EstadoPeticion.ACEPTADA):
            validar_horario_dentro_de_atencion(
                self.hora_inicio,
                self.hora_fin,
                ConfiguracionEmpresa.vigente(),
            )
            superpuestas = self.reservas_superpuestas()
            if superpuestas:
                otra = superpuestas[0]
                raise ValidationError(
                    f'El espacio {self.espacio.codigo} ya está reservado el '
                    f'{otra.fecha_solicitada:%d/%m/%Y} de {otra.hora_inicio:%H:%M} a '
                    f'{(otra.hora_fin or datetime.max.time()):%H:%M} hs.'
                )

    def clean(self):
        """
        Sobrescribe clean() para validar reglas de negocio multi-campo:
        1. Coherencia entre cantidad de asistentes y capacidad del espacio elegido.
        2. Reservas: horario obligatorio, no en el pasado, dentro del horario de
           atención y sin superponerse con otra reserva aceptada del mismo espacio.
        3. Si el estado es ACEPTADA o DENEGADA, exige que `evaluado_por` sea un
           Administrador (Nivel 2) o Superadministrador (Nivel 3).
        4. Si el estado es PENDIENTE, no puede tener evaluador.
        """
        super().clean()

        if self.tipo == self.TipoPeticion.RESERVA_ESPACIO and not self.espacio_id:
            raise ValidationError({'espacio': 'Una reserva debe indicar el espacio a reservar.'})
        if self.tipo == self.TipoPeticion.CONSULTA_GENERAL and (self.hora_inicio or self.horas):
            raise ValidationError(
                'Una consulta no lleva horario: para ocupar un espacio, solicite una reserva.'
            )

        validar_cupo_espacio(self.espacio, self.cantidad_personas)
        self._validar_reserva()

        es_consulta = self.tipo == self.TipoPeticion.CONSULTA_GENERAL
        if self.estado == self.EstadoPeticion.RESPONDIDA:
            if not es_consulta:
                raise ValidationError('Solo las consultas pueden quedar en estado Respondida.')
            if not self.respuesta.strip():
                raise ValidationError({'respuesta': 'Una consulta respondida debe tener la respuesta.'})
            validar_evaluador_autorizado(self.evaluado_por)
            if not self.fecha_resolucion:
                self.fecha_resolucion = timezone.now()
        elif self.estado in (self.EstadoPeticion.ACEPTADA, self.EstadoPeticion.DENEGADA):
            validar_evaluador_autorizado(self.evaluado_por)
            if not self.fecha_resolucion:
                self.fecha_resolucion = timezone.now()
        elif self.estado == self.EstadoPeticion.PENDIENTE:
            if self.evaluado_por is not None:
                raise ValidationError(
                    'Una petición en estado PENDIENTE no puede tener asignado un evaluador.'
                )

    def resolver(self, operador_staff, nuevo_estado, observacion=''):
        """
        Método de dominio para que un Administrador (Nivel 2) o Superadministrador
        (Nivel 3) acepte o deniegue una petición PENDIENTE de forma validada.
        """
        if self.estado != self.EstadoPeticion.PENDIENTE:
            raise ValidationError(
                f'La petición ya fue resuelta ({self.get_estado_display()}) y no puede '
                'volver a evaluarse.'
            )
        if nuevo_estado not in (self.EstadoPeticion.ACEPTADA, self.EstadoPeticion.DENEGADA):
            raise ValidationError('El estado de resolución debe ser ACEPTADA o DENEGADA.')
        if self.tipo == self.TipoPeticion.CONSULTA_GENERAL:
            raise ValidationError(
                'Las consultas no se aceptan ni se deniegan: respóndalas desde la bandeja de consultas.'
            )
        if nuevo_estado == self.EstadoPeticion.ACEPTADA and self.esta_vencida:
            raise ValidationError(
                'La reserva no puede aceptarse porque su horario de inicio ya pasó. '
                'Puede denegarla para cerrarla.'
            )

        self.evaluado_por = operador_staff
        self.estado = nuevo_estado
        self.observacion_resolucion = observacion.strip() or (
            'Solicitud aprobada por la administración.'
            if nuevo_estado == self.EstadoPeticion.ACEPTADA
            else 'Solicitud denegada por disponibilidad o criterios operativos.'
        )
        self.fecha_resolucion = timezone.now()
        try:
            self.save()
        except ValidationError:
            self.estado = self.EstadoPeticion.PENDIENTE
            self.evaluado_por = None
            self.observacion_resolucion = ''
            self.fecha_resolucion = None
            raise

    def responder(self, operador_staff, texto):
        """
        Método de dominio para que un Administrador (Nivel 2) o Superadministrador
        (Nivel 3) responda una consulta PENDIENTE. La respuesta queda visible en
        el panel del usuario.
        """
        if self.tipo != self.TipoPeticion.CONSULTA_GENERAL:
            raise ValidationError('Solo las consultas se responden; las reservas se aceptan o deniegan.')
        if self.estado != self.EstadoPeticion.PENDIENTE:
            raise ValidationError(
                f'La consulta ya fue cerrada ({self.get_estado_display()}) y no puede volver a responderse.'
            )
        texto = (texto or '').strip()
        if len(texto) < 5:
            raise ValidationError({'respuesta': 'Escriba una respuesta de al menos 5 caracteres.'})

        self.evaluado_por = operador_staff
        self.estado = self.EstadoPeticion.RESPONDIDA
        self.respuesta = texto
        self.fecha_resolucion = timezone.now()
        try:
            self.save()
        except ValidationError:
            self.estado = self.EstadoPeticion.PENDIENTE
            self.evaluado_por = None
            self.respuesta = ''
            self.fecha_resolucion = None
            raise

    def cancelar(self, usuario):
        """Permite al solicitante retirar su petición mientras siga PENDIENTE."""
        if usuario.pk != self.solicitante_id:
            raise ValidationError('Solo el solicitante puede cancelar esta petición.')
        if self.estado != self.EstadoPeticion.PENDIENTE:
            raise ValidationError(
                'Solo pueden cancelarse peticiones que siguen pendientes de revisión.'
            )
        self.estado = self.EstadoPeticion.CANCELADA
        self.observacion_resolucion = 'Cancelada por el usuario.'
        self.fecha_resolucion = timezone.now()
        self.save()

    CAMPOS_EDITABLES_RESERVA = (
        'fecha_solicitada',
        'hora_inicio',
        'horas',
        'cantidad_personas',
        'descripcion',
    )

    @property
    def puede_editarse(self):
        """True si es una reserva de espacio que sigue pendiente de revisión."""
        return self.estado == self.EstadoPeticion.PENDIENTE and self.es_reserva_con_horario

    def editar(self, usuario, **datos):
        """
        Permite al solicitante modificar una reserva propia mientras siga PENDIENTE.

        Solo cambia fecha, horario, duración, personas y detalle; el espacio se
        mantiene (para otro espacio corresponde una nueva solicitud). Vuelve a
        aplicar todas las validaciones de la reserva: horario futuro, horario de
        atención, capacidad y superposición con reservas aceptadas.
        """
        if usuario.pk != self.solicitante_id:
            raise ValidationError('Solo el solicitante puede modificar esta reserva.')
        if not self.puede_editarse:
            raise ValidationError(
                'Solo pueden modificarse reservas de espacio que siguen pendientes de revisión.'
            )
        campos_invalidos = set(datos) - set(self.CAMPOS_EDITABLES_RESERVA)
        if campos_invalidos:
            raise ValidationError(f'Campos no editables: {", ".join(sorted(campos_invalidos))}.')

        originales = {campo: getattr(self, campo) for campo in datos}
        for campo, valor in datos.items():
            setattr(self, campo, valor)
        try:
            if not (self.hora_inicio and self.horas):
                raise ValidationError('Indique la hora de inicio y la duración de la reserva.')
            if self.esta_vencida:
                raise ValidationError({
                    'hora_inicio': 'El nuevo horario de la reserva ya pasó. Elija uno futuro.'
                })
            self.save()
        except ValidationError:
            for campo, valor in originales.items():
                setattr(self, campo, valor)
            raise

    def save(self, *args, **kwargs):
        """Garantiza la ejecución de self.full_clean() antes de guardar en la BD."""
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return (
            f'Petición #{self.pk or "Nueva"} - {self.asunto} '
            f'({self.solicitante.username} | {self.get_estado_display()})'
        )
