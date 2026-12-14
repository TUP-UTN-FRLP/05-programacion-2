from django.test import TestCase

# Create your tests here.
from decimal import Decimal

from django.test import SimpleTestCase

from .servicios import (
    ABONADA,
    PARCIAL,
    PENDIENTE,
    calcular_estado_pago,
    calcular_saldo,
    calcular_total_abonado,
    validar_importe,
)


class CalculosDePagoTests(SimpleTestCase):
    """Reglas de pagos que no dependen de la base de datos."""

    def test_sin_pagos_el_total_abonado_es_cero(self):
        self.assertEqual(calcular_total_abonado([]), Decimal('0'))

    def test_suma_los_pagos(self):
        self.assertEqual(calcular_total_abonado([5000, '2500.50']), Decimal('7500.50'))

    def test_saldo_resta_lo_abonado(self):
        self.assertEqual(calcular_saldo(15000, [5000]), Decimal('10000'))

    def test_sin_pagos_el_estado_es_pendiente(self):
        self.assertEqual(calcular_estado_pago(15000, []), PENDIENTE)

    def test_pago_parcial_deja_parcialmente_abonada(self):
        self.assertEqual(calcular_estado_pago(15000, [5000]), PARCIAL)

    def test_completar_el_saldo_deja_abonada(self):
        self.assertEqual(calcular_estado_pago(15000, [5000, 10000]), ABONADA)


class ValidarImporteTests(SimpleTestCase):
    """Un importe válido es mayor que 0 y no supera el saldo."""

    def test_importe_valido(self):
        self.assertEqual(validar_importe(5000, 15000), Decimal('5000'))

    def test_importe_igual_al_saldo_es_valido(self):
        self.assertEqual(validar_importe(15000, 15000), Decimal('15000'))

    def test_importe_cero_es_invalido(self):
        with self.assertRaises(ValueError):
            validar_importe(0, 15000)

    def test_importe_negativo_es_invalido(self):
        with self.assertRaises(ValueError):
            validar_importe(-500, 15000)

    def test_importe_mayor_al_saldo_es_invalido(self):
        with self.assertRaises(ValueError):
            validar_importe(20000, 15000)

    def test_no_se_paga_una_reserva_ya_abonada(self):
        with self.assertRaises(ValueError):
            validar_importe(100, 0)

    def test_importe_que_no_es_numero_es_invalido(self):
        with self.assertRaises(TypeError):
            validar_importe('mil', 15000)