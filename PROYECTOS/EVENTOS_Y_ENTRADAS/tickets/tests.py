from datetime import time, timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from asistentes.models import Asistente
from eventos.models import Evento

from .models import Ticket
from .servicios import cancelar_entrada, vender_entrada


def crear_asistente(dni):
    return Asistente.objects.create(nombre='Ana', apellido='Gómez', dni=dni)


def crear_evento(capacidad=10):
    return Evento.objects.create(
        nombre='Evento de prueba',
        lugar='Teatro',
        fecha=timezone.localdate() + timedelta(days=7),
        hora=time(20, 0),
        capacidad=capacidad,
    )


class VenderEntradaTests(TestCase):

    def test_vender_entrada_crea_un_ticket_con_codigo(self):
        asistente = crear_asistente('11111111')
        evento = crear_evento()

        ticket = vender_entrada(asistente, evento)

        self.assertTrue(Ticket.objects.filter(pk=ticket.pk).exists())
        self.assertEqual(ticket.asistente, asistente)
        self.assertEqual(ticket.evento, evento)
        self.assertEqual(len(ticket.codigo), 10)

    def test_no_permite_dos_entradas_del_mismo_asistente_para_el_mismo_evento(self):
        asistente = crear_asistente('22222222')
        evento = crear_evento()
        vender_entrada(asistente, evento)

        with self.assertRaises(ValidationError) as contexto:
            vender_entrada(asistente, evento)

        self.assertEqual(contexto.exception.code, 'entrada_duplicada')

    def test_no_supera_la_capacidad_del_evento(self):
        evento = crear_evento(capacidad=1)
        vender_entrada(crear_asistente('33333333'), evento)

        with self.assertRaises(ValidationError) as contexto:
            vender_entrada(crear_asistente('44444444'), evento)

        self.assertEqual(contexto.exception.code, 'sin_cupo')


class CancelarEntradaTests(TestCase):

    def test_no_permite_cancelar_una_entrada_ya_usada(self):
        ticket = Ticket.objects.create(
            asistente=crear_asistente('55555555'),
            evento=crear_evento(),
            usado=True,
            fecha_uso=timezone.now(),
        )

        with self.assertRaises(ValidationError) as contexto:
            cancelar_entrada(ticket)

        self.assertEqual(contexto.exception.code, 'cancelar_usada')
        self.assertTrue(Ticket.objects.filter(pk=ticket.pk).exists())

    def test_cancelar_libera_el_lugar_y_permite_volver_a_comprar(self):
        asistente = crear_asistente('66666666')
        evento = crear_evento(capacidad=1)
        ticket = vender_entrada(asistente, evento)

        cancelar_entrada(ticket)

        self.assertFalse(Ticket.objects.filter(pk=ticket.pk).exists())
        nuevo_ticket = vender_entrada(asistente, evento)
        self.assertTrue(Ticket.objects.filter(pk=nuevo_ticket.pk).exists())
