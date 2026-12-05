"""Pruebas unitarias y de vistas para la aplicación reservas."""

from datetime import date, time
from decimal import Decimal

from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse

from canchas.models import CanchaBasquet, CanchaFutbol
from clientes.models import Cliente
from reservas.models import Reserva


class ReservaModelTest(TestCase):
    """Pruebas del modelo Reserva y sus propiedades calculadas."""

    def setUp(self):
        self.cliente = Cliente.objects.create(
            nombre="Martín López",
            dni="34555666",
            telefono="221-400-1122",
        )
        self.cancha = CanchaFutbol.objects.create(
            nombre="Cancha Fútbol 5 Principal",
            precio_hora=Decimal("22000.00"),
            estado=True,
            cantidad_jugadores=10,
            es_techada=True,
        )

    def test_propiedades_y_estado_por_defecto(self):
        reserva = Reserva.objects.create(
            cliente=self.cliente,
            cancha=self.cancha,
            fecha=date(2026, 12, 10),
            hora_inicio=time(18, 0),
            horas=2,
        )

        self.assertEqual(reserva.estado, Reserva.ESTADO_RESERVADO)
        self.assertEqual(reserva.hora_fin, time(20, 0))
        self.assertEqual(reserva.monto_total, Decimal("44000.00"))

    def test_proteccion_al_eliminar_cliente_o_cancha_con_reserva(self):
        Reserva.objects.create(
            cliente=self.cliente,
            cancha=self.cancha,
            fecha=date(2026, 12, 11),
            hora_inicio=time(19, 0),
            horas=1,
        )

        with self.assertRaises(ProtectedError):
            self.cliente.delete()

        with self.assertRaises(ProtectedError):
            self.cancha.delete()


class ReservaCrudViewsTest(TestCase):
    """Pruebas de integración del CRUD de reservas."""

    def setUp(self):
        self.cliente = Cliente.objects.create(
            nombre="Lucía Fernández",
            dni="36777888",
            telefono="221-500-3344",
        )
        self.cancha = CanchaBasquet.objects.create(
            nombre="Cancha Básquet Central",
            precio_hora=Decimal("18000.00"),
            estado=True,
            es_techada=True,
        )
        self.reserva = Reserva.objects.create(
            cliente=self.cliente,
            cancha=self.cancha,
            fecha=date(2026, 12, 12),
            hora_inicio=time(16, 0),
            horas=1,
            estado=Reserva.ESTADO_RESERVADO,
        )

    def test_lista_reservas(self):
        url = reverse("reservas:lista")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Cancha Básquet Central")
        self.assertContains(response, "Lucía Fernández")

    def test_detalle_reserva(self):
        url = reverse("reservas:detalle", kwargs={"pk": self.reserva.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "16:00")
        self.assertContains(response, "17:00")
        self.assertContains(response, "$18000,00")

    def test_crear_reserva_valida(self):
        url = reverse("reservas:crear")
        datos = {
            "cliente": self.cliente.pk,
            "cancha": self.cancha.pk,
            "fecha": "2026-12-15",
            "hora_inicio": "20:00",
            "horas": "3",
            "estado": Reserva.ESTADO_PAGADO,
        }
        response = self.client.post(url, data=datos)
        self.assertEqual(response.status_code, 302)

        creada = Reserva.objects.get(
            fecha=date(2026, 12, 15),
            hora_inicio=time(20, 0),
        )
        self.assertEqual(creada.horas, 3)
        self.assertEqual(creada.estado, Reserva.ESTADO_PAGADO)
        self.assertEqual(creada.monto_total, Decimal("54000.00"))
        self.assertRedirects(
            response,
            reverse("reservas:detalle", kwargs={"pk": creada.pk}),
        )

    def test_editar_reserva_valida(self):
        url = reverse("reservas:editar", kwargs={"pk": self.reserva.pk})
        datos = {
            "cliente": self.cliente.pk,
            "cancha": self.cancha.pk,
            "fecha": "2026-12-12",
            "hora_inicio": "17:00",
            "horas": "2",
            "estado": Reserva.ESTADO_PAGADO,
        }
        response = self.client.post(url, data=datos)
        self.assertEqual(response.status_code, 302)

        self.reserva.refresh_from_db()
        self.assertEqual(self.reserva.hora_inicio, time(17, 0))
        self.assertEqual(self.reserva.hora_fin, time(19, 0))
        self.assertEqual(self.reserva.horas, 2)
        self.assertEqual(self.reserva.estado, Reserva.ESTADO_PAGADO)
        self.assertEqual(self.reserva.monto_total, Decimal("36000.00"))

    def test_eliminar_reserva_flujo_completo(self):
        url = reverse("reservas:eliminar", kwargs={"pk": self.reserva.pk})

        response_get = self.client.get(url)
        self.assertEqual(response_get.status_code, 200)
        self.assertEqual(Reserva.objects.count(), 1)

        response_post = self.client.post(url)
        self.assertEqual(response_post.status_code, 302)
        self.assertEqual(Reserva.objects.count(), 0)
        self.assertRedirects(response_post, reverse("reservas:lista"))
