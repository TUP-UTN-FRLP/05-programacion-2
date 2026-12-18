"""Historial (D-88): quién del personal cargó, cambió o eliminó algo, y cuándo.

Son tres piezas cortas:
1. El middleware anota qué usuario está haciendo cada pedido web.
2. Las señales de Django avisan cuando se guarda o se elimina algo.
3. `anotar` escribe el renglón, solo si hay alguien del personal.

Lo que hacen los visitantes desde la página no se anota.
"""
from contextlib import contextmanager
from contextvars import ContextVar

from django.apps import apps
from django.db.models.signals import post_delete, post_save

from .models import Empleado, RegistroCambio

# Lo que se anota. Para sumar un modelo alcanza con agregarlo acá.
MODELOS = [
    "huespedes.Huesped",
    "habitaciones.Habitacion", "habitaciones.Comodidad", "habitaciones.Temporada",
    "reservas.Evento", "reservas.Reserva", "reservas.Pago", "reservas.Pedido", "reservas.Resena",
    "oficina.Actividad", "oficina.Empleado", "oficina.CambioSueldo",
    "oficina.CategoriaGasto", "oficina.Gasto", "oficina.Promocion",
    "oficina.PaginaWeb", "oficina.FechaEspecial", "oficina.CierreCaja",
]

_usuario = ContextVar("usuario_del_historial", default=None)


@contextmanager
def actuando_como(usuario):
    """Lo que se guarde dentro del bloque queda a nombre de `usuario`."""
    marca = _usuario.set(usuario)
    try:
        yield
    finally:  # pase lo que pase, se olvida
        _usuario.reset(marca)


class RecordarUsuarioMiddleware:
    """Envuelve cada pedido web con actuando_como(request.user). Va después de AuthenticationMiddleware."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        with actuando_como(request.user):
            return self.get_response(request)


def anotar(accion, instancia):
    """Escribe un renglón: quién, qué hizo y con qué. Sin nadie del personal, no hace nada."""
    usuario = _usuario.get()
    if usuario is None or not usuario.is_authenticated:
        return
    empleado = Empleado.objects.filter(usuario_id=usuario.pk).first()
    objeto = f"{instancia._meta.verbose_name}: {instancia}"
    if hasattr(instancia, "get_estado_display"):
        objeto += f" · {instancia.get_estado_display()}"  # así se ve si se canceló o se confirmó
    RegistroCambio.objects.create(
        quien=empleado.nombre if empleado else usuario.get_username(), accion=accion, objeto=objeto[:200],
    )


def al_guardar(sender, instance, created, raw=False, **kwargs):
    """Señal post_save. `raw` es una carga de datos de Django, no alguien trabajando."""
    if not raw:
        anotar(RegistroCambio.ALTA if created else RegistroCambio.CAMBIO, instance)


def al_eliminar(sender, instance, **kwargs):
    """Señal post_delete."""
    anotar(RegistroCambio.BORRADO, instance)


def conectar():
    """Conecta las señales (se llama desde OficinaConfig.ready). dispatch_uid evita conectarlas dos veces."""
    for etiqueta in MODELOS:
        modelo = apps.get_model(etiqueta)
        post_save.connect(al_guardar, sender=modelo, dispatch_uid=f"historial_guardar_{etiqueta}")
        post_delete.connect(al_eliminar, sender=modelo, dispatch_uid=f"historial_eliminar_{etiqueta}")
