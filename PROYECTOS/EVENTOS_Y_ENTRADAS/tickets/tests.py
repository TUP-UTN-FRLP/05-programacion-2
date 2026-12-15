import re
from datetime import date
from decimal import Decimal
from unittest import mock

from django.db import IntegrityError, transaction
from django.test import TestCase

from asistentes.models import Asistente
from eventos.models import Evento
from tickets.models import Ticket


class TicketTests(TestCase):

    def setUp(self):
        self.asistente = Asistente.objects.create(
            nombre='juan', apellido='cito', dni='55555555'
        )
        self.otro_asistente = Asistente.objects.create(
            nombre='vegetta', apellido='sietesietesiete', dni='77777777'
        )
        self.evento = Evento.objects.create(
            nombre='recital',
            lugar='luna park',
            fecha=date(2026, 12, 20),
            capacidad=100,
            precio=Decimal('1500.00'),
        )

    def test_save_genera_codigo_de_10_caracteres_hex_en_mayusculas(self):
        # Al guardar sin código, se genera uno de 10 caracteres hexadecimales en mayúsculas
        ticket = Ticket.objects.create(asistente=self.asistente, evento=self.evento)
        self.assertEqual(len(ticket.codigo), 10)
        self.assertRegex(ticket.codigo, r'^[0-9A-F]{10}$')

    def test_save_no_sobrescribe_codigo_existente(self):
        # Si el ticket ya tiene código, save() lo conserva
        ticket = Ticket(asistente=self.asistente, evento=self.evento, codigo='ABCDEF1234')
        ticket.save()
        ticket.refresh_from_db()
        self.assertEqual(ticket.codigo, 'ABCDEF1234')

    def test_asistente_no_puede_tener_dos_tickets_para_el_mismo_evento(self):
        # La combinación asistente + evento es única
        Ticket.objects.create(asistente=self.asistente, evento=self.evento)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Ticket.objects.create(asistente=self.asistente, evento=self.evento)

    def test_clean_delega_en_validar_coherencia_uso(self):
        # clean() llama a validar_coherencia_uso con los campos usado y fecha_uso
        ticket = Ticket(asistente=self.asistente, evento=self.evento, usado=True)
        with mock.patch('tickets.models.validar_coherencia_uso') as validar:
            ticket.clean()
        validar.assert_called_once_with(True, None)

    def test_borrar_evento_elimina_sus_tickets(self):
        # Al borrar un evento se borran sus tickets (on_delete=CASCADE) y related_name 'tickets' funciona
        Ticket.objects.create(asistente=self.asistente, evento=self.evento)
        Ticket.objects.create(asistente=self.otro_asistente, evento=self.evento)
        self.assertEqual(self.evento.tickets.count(), 2)

        self.evento.delete()
        self.assertEqual(Ticket.objects.count(), 0)
