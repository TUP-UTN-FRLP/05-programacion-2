from datetime import date, time
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase

from eventos.models import Evento


class EventoTests(TestCase):

    def _evento(self, **extra):
        """Crea un Evento válido en memoria, sobrescribiendo campos con extra."""
        datos = {
            'nombre': 'recital de rock',
            'lugar': 'luna park',
            'fecha': date(2026, 12, 20),
            'capacidad': 100,
            'precio': Decimal('1500.00'),
        }
        datos.update(extra)
        return Evento(**datos)

    def test_str_titula_nombre_y_lugar_y_agrega_fecha(self):
        # __str__ devuelve nombre y lugar en formato título, seguidos de la fecha
        evento = self._evento()
        self.assertEqual(str(evento), 'Recital De Rock, Luna Park, 2026-12-20')

    def test_capacidad_minima_es_1(self):
        # La capacidad no puede ser menor a 1
        evento = self._evento(capacidad=0)
        with self.assertRaises(ValidationError) as ctx:
            evento.full_clean()
        self.assertIn('capacidad', ctx.exception.message_dict)

    def test_precio_no_puede_ser_negativo(self):
        # El precio debe ser mayor o igual a 0
        evento = self._evento(precio=Decimal('-1'))
        with self.assertRaises(ValidationError) as ctx:
            evento.full_clean()
        self.assertIn('precio', ctx.exception.message_dict)

    def test_str_muestra_nombre_lugar_y_fecha(self):
        evento = Evento.objects.create(
            nombre='noche de rock',
            lugar='teatro coliseo',
            fecha=date(2027, 3, 10),
            hora=time(21, 0),
            capacidad=100,
        )

        self.assertEqual(str(evento), 'Noche De Rock, Teatro Coliseo, 2027-03-10')
