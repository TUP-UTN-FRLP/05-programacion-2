from datetime import date, time, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from canchas.models import Cancha, Deporte, Reserva
from usuarios.models import Usuario

from . import servicios
from .models import Pago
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


class DatosDePrueba(TestCase):
    """Una cancha de $10.000 la hora y una reserva de 2 horas: total $20.000."""

    def setUp(self):
        deporte = Deporte.objects.create(nombre='Fútbol 5')
        self.cancha = Cancha.objects.create(
            deporte=deporte, tipo='Sintética', nombre='Cancha uno', precio_hora='10000.00'
        )
        self.staff = Usuario.objects.create_user(
            email='staff@pagos.test', password='ClaveSegura#2026',
            nombre='Sofía', apellido='Staff', dni='40123456',
            telefono='2215551236', fecha_nacimiento='1990-01-01', is_staff=True,
        )
        self.cliente = Usuario.objects.create_user(
            email='cliente@pagos.test', password='ClaveSegura#2026',
            nombre='Clara', apellido='Cliente', dni='42123456',
            telefono='2215551234', fecha_nacimiento='2000-01-01',
        )
        self.reserva = Reserva.objects.create(
            cancha=self.cancha, usuario=self.cliente, cliente='Clara Cliente',
            fecha=date.today() + timedelta(days=1),
            hora_inicio=time(18), hora_fin=time(20),
            estado=Reserva.Estado.CONFIRMADA,
        )

    def pagar(self, importe, medio=Pago.MedioPago.EFECTIVO):
        return servicios.registrar_pago(self.reserva, importe, medio, self.staff)


class ServiciosDePagoTests(DatosDePrueba):
    """Reglas de pagos que usan la base de datos."""

    def test_importe_de_la_reserva_es_precio_por_duracion(self):
        self.assertEqual(servicios.importe_de_reserva(self.reserva), Decimal('20000.00'))

    def test_pago_parcial_deja_saldo_y_estado_parcial(self):
        self.pagar(5000)
        resumen = servicios.resumen_de_reserva(self.reserva)
        self.assertEqual(resumen['saldo'], Decimal('15000.00'))
        self.assertEqual(resumen['estado'], PARCIAL)

    def test_completar_el_saldo_deja_abonada(self):
        self.pagar(5000)
        self.pagar(15000)
        self.assertEqual(servicios.resumen_de_reserva(self.reserva)['estado'], ABONADA)

    def test_no_se_puede_pagar_mas_que_el_saldo(self):
        with self.assertRaises(ValueError):
            self.pagar(25000)
        self.assertEqual(Pago.objects.count(), 0)

    def test_no_se_paga_una_reserva_cancelada(self):
        self.reserva.estado = Reserva.Estado.CANCELADA
        self.reserva.save()
        with self.assertRaises(ValueError):
            self.pagar(5000)

    def test_la_fecha_de_pago_no_puede_ser_futura(self):
        with self.assertRaises(ValidationError):
            Pago.objects.create(
                reserva=self.reserva, importe=5000, medio_pago=Pago.MedioPago.EFECTIVO,
                fecha=date.today() + timedelta(days=1), registrado_por=self.staff,
            )

    def test_anular_devuelve_el_saldo_y_guarda_el_historial(self):
        pago = self.pagar(5000)
        servicios.anular_pago(pago, 'Importe equivocado', self.staff)
        pago.refresh_from_db()
        self.assertEqual(pago.estado, Pago.Estado.ANULADO)
        self.assertEqual(pago.anulado_por, self.staff)
        self.assertEqual(servicios.resumen_de_reserva(self.reserva)['saldo'], Decimal('20000.00'))

    def test_anular_sin_motivo_es_invalido(self):
        pago = self.pagar(5000)
        with self.assertRaises(ValueError):
            servicios.anular_pago(pago, '   ', self.staff)

    def test_no_se_anula_dos_veces(self):
        pago = self.pagar(5000)
        servicios.anular_pago(pago, 'Error de carga', self.staff)
        with self.assertRaises(ValueError):
            servicios.anular_pago(pago, 'Otra vez', self.staff)

    def test_caja_suma_por_medio_de_pago_sin_anulados(self):
        self.pagar(5000, Pago.MedioPago.EFECTIVO)
        self.pagar(3000, Pago.MedioPago.TRANSFERENCIA)
        anulado = self.pagar(2000, Pago.MedioPago.EFECTIVO)
        servicios.anular_pago(anulado, 'Error de carga', self.staff)

        caja = servicios.resumen_caja(date.today())
        por_medio = {fila['medio']: fila['total'] for fila in caja['por_medio']}
        self.assertEqual(caja['total'], Decimal('8000.00'))
        self.assertEqual(por_medio['Efectivo'], Decimal('5000.00'))
        self.assertEqual(por_medio['Transferencia bancaria'], Decimal('3000.00'))
        self.assertEqual(caja['anulados'].count(), 1)


class VistasDePagoTests(DatosDePrueba):
    """Las pantallas responden y solo las usa el personal."""

    def test_un_cliente_no_puede_ver_la_caja(self):
        self.client.force_login(self.cliente)
        respuesta = self.client.get(reverse('pagos:caja'))
        self.assertEqual(respuesta.status_code, 302)

    def test_el_staff_ve_la_caja(self):
        self.client.force_login(self.staff)
        self.pagar(5000)
        respuesta = self.client.get(reverse('pagos:caja'))
        self.assertContains(respuesta, '$5.000,00')

    def test_el_staff_ve_los_pagos_de_una_reserva(self):
        self.client.force_login(self.staff)
        respuesta = self.client.get(reverse('pagos:reserva', args=[self.reserva.pk]))
        self.assertContains(respuesta, 'Saldo pendiente')

    def test_registrar_pago_desde_el_formulario(self):
        self.client.force_login(self.staff)
        url = reverse('pagos:registrar', args=[self.reserva.pk])
        respuesta = self.client.post(url, {
            'importe': '5000', 'fecha': date.today().isoformat(),
            'medio_pago': Pago.MedioPago.EFECTIVO, 'observacion': 'Seña',
        })
        self.assertRedirects(respuesta, reverse('pagos:reserva', args=[self.reserva.pk]))
        self.assertEqual(Pago.objects.get().importe, Decimal('5000.00'))

    def test_el_formulario_rechaza_un_importe_mayor_al_saldo(self):
        self.client.force_login(self.staff)
        url = reverse('pagos:registrar', args=[self.reserva.pk])
        respuesta = self.client.post(url, {
            'importe': '30000', 'fecha': date.today().isoformat(),
            'medio_pago': Pago.MedioPago.EFECTIVO,
        })
        self.assertContains(respuesta, 'no puede superar el saldo')
        self.assertEqual(Pago.objects.count(), 0)

    def test_anular_desde_la_pantalla(self):
        self.client.force_login(self.staff)
        pago = self.pagar(5000)
        self.client.post(reverse('pagos:anular', args=[pago.pk]), {'motivo': 'Error de carga'})
        pago.refresh_from_db()
        self.assertEqual(pago.estado, Pago.Estado.ANULADO)