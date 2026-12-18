"""URLs de la app reservas.

Públicas: la portada (""), la búsqueda por fechas (D-56, D-60), el pedido y su página de estado (D-90).
Con login: el panel "Hoy", reservas, pagos, comprobantes y marcas de habitación.
Las apps base solo las nombran desde templates, nunca desde Python.
"""

from django.urls import path

from . import views

app_name = "reservas"

urlpatterns = [
    path("", views.portada, name="portada"),
    path("disponibilidad/", views.disponibilidad, name="disponibilidad"),
    path("pedir/", views.crear_pedido, name="crear_pedido"),
    path("pedido/<str:codigo>/", views.estado_pedido, name="estado_pedido"),
    path("pedidos/<int:pk>/", views.responder_pedido, name="responder_pedido"),
    path("pedidos/<int:pk>/rechazar/", views.rechazar_pedido, name="rechazar_pedido"),
    path("opiniones/", views.opiniones, name="opiniones"),
    path("opiniones/revisar/", views.revisar_opiniones, name="revisar_opiniones"),
    path("opiniones/<int:pk>/revisar/", views.revisar_opinion, name="revisar_opinion"),
    path("opinar/<str:token>/", views.opinar, name="opinar"),
    path("hoy/", views.panel, name="panel"),
    path("hoy/imprimir/", views.hoja_del_dia, name="hoja_del_dia"),
    path("hoy/habitaciones/<int:pk>/marcar/", views.marcar_habitacion, name="marcar_habitacion"),
    path("reservas/", views.listar_reservas, name="listar_reservas"),
    path("reservas/nueva/", views.crear_reserva, name="crear_reserva"),
    path("reservas/<int:pk>/", views.detalle_reserva, name="detalle_reserva"),
    path("reservas/<int:pk>/imprimir/", views.ficha_para_firmar, name="ficha_para_firmar"),
    path("reservas/<int:pk>/cancelar/", views.cancelar_reserva, name="cancelar_reserva"),
    path("reservas/<int:pk>/pago/", views.registrar_pago, name="registrar_pago"),
    path("reservas/<int:pk>/devolucion/", views.registrar_devolucion, name="registrar_devolucion"),
    path("reservas/<int:pk>/descuento/", views.hacer_descuento, name="hacer_descuento"),
    path("reservas/<int:pk>/llegada/", views.registrar_llegada, name="registrar_llegada"),
    path("reservas/<int:pk>/salida/", views.registrar_salida, name="registrar_salida"),
    path("reservas/<int:pk>/cambiar/", views.mover_reserva, name="mover_reserva"),
    path("reservas/<int:pk>/recuperar/", views.recuperar_reserva, name="recuperar_reserva"),
    path("reservas/<int:pk>/personas/", views.cargar_acompanantes, name="cargar_acompanantes"),
    path("personas/<int:pk>/editar/", views.editar_acompanante, name="editar_acompanante"),
    path("personas/<int:pk>/quitar/", views.quitar_acompanante, name="quitar_acompanante"),
    path("eventos/", views.listar_eventos, name="listar_eventos"),
    path("eventos/nuevo/", views.crear_evento, name="crear_evento"),
    path("eventos/<int:pk>/", views.detalle_evento, name="detalle_evento"),
    path("eventos/<int:pk>/imprimir/", views.lista_del_evento, name="lista_del_evento"),
    path("eventos/<int:pk>/personas/", views.cargar_invitados, name="cargar_invitados"),
    path("eventos/<int:pk>/pago/", views.pagar_evento, name="pagar_evento"),
    path("eventos/<int:pk>/devolucion/", views.devolver_evento, name="devolver_evento"),
    path("eventos/<int:pk>/cancelar/", views.cancelar_evento, name="cancelar_evento"),
    path("eventos/<int:pk>/recuperar/", views.recuperar_evento, name="recuperar_evento"),
    path("eventos/<int:pk>/marcar/", views.marcar_evento, name="marcar_evento"),
    path("pagos/<int:pk>/comprobante/", views.ver_comprobante, name="ver_comprobante"),
]
