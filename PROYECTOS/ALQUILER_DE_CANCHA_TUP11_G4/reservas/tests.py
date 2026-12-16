"""Pruebas unitarias y de vistas para la aplicación reservas."""

from datetime import date, time
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse

from canchas.models import CanchaBasquet, CanchaFutbol
from clientes.models import Cliente
from reservas.models import Reserva
from reservas.servicios import (
    actualizar_reserva,
    crear_reserva,
    validar_duracion_horas,
)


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

    def test_eliminar_cliente_pone_reserva_en_null_y_cancha_protege(self):
        reserva_cliente = Reserva.objects.create(
            cliente=self.cliente,
            cancha=self.cancha,
            fecha=date(2026, 12, 11),
            hora_inicio=time(19, 0),
            horas=1,
        )

        self.cliente.delete()
        reserva_cliente.refresh_from_db()
        self.assertIsNone(reserva_cliente.cliente)
        self.assertIn("Cliente eliminado", str(reserva_cliente))

        otro_cliente = Cliente.objects.create(
            nombre="Carlos Ruiz",
            dni="34999888",
            telefono="221-400-3344",
        )
        Reserva.objects.create(
            cliente=otro_cliente,
            cancha=self.cancha,
            fecha=date(2026, 12, 12),
            hora_inicio=time(20, 0),
            horas=1,
        )

        with self.assertRaises(ProtectedError):
            self.cancha.delete()


class ReservaCrudViewsTest(TestCase):
    """Pruebas de integración del CRUD de reservas."""

    def setUp(self):
        User = get_user_model()
        self.usuario = User.objects.create_user(
            username="admin_test",
            password="Password123!",
        )
        self.client.force_login(self.usuario)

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

    def test_acceso_sin_login_redirige_a_iniciar_sesion(self):
        self.client.logout()
        response = self.client.get(reverse("reservas:lista"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("iniciar_sesion"), response["Location"])


class ReservaServiciosTest(TestCase):
    """Pruebas de las reglas de negocio en reservas.servicios."""

    def setUp(self):
        User = get_user_model()
        self.usuario = User.objects.create_user(
            username="admin_test",
            password="Password123!",
        )
        self.client.force_login(self.usuario)

        self.cliente = Cliente.objects.create(
            nombre="Sofía Giménez",
            dni="38999111",
            telefono="221-412-7890",
        )
        self.cancha = CanchaFutbol.objects.create(
            nombre="Cancha Fútbol 7 Sur",
            precio_hora=Decimal("25000.00"),
            estado=True,
            cantidad_jugadores=14,
            es_techada=False,
        )
        self.cancha_inactiva = CanchaBasquet.objects.create(
            nombre="Cancha Básquet En Obra",
            precio_hora=Decimal("18000.00"),
            estado=False,
            es_techada=True,
        )
        self.reserva_base = crear_reserva(
            cliente=self.cliente,
            cancha=self.cancha,
            fecha=date(2026, 12, 20),
            hora_inicio=time(18, 0),
            horas=2,
            estado=Reserva.ESTADO_RESERVADO,
        )

    def test_horario_fuera_de_atencion_rechazado(self):
        with self.assertRaises(ValidationError):
            crear_reserva(
                cliente=self.cliente,
                cancha=self.cancha,
                fecha=date(2026, 12, 20),
                hora_inicio=time(7, 0),
                horas=1,
            )

        with self.assertRaises(ValidationError):
            crear_reserva(
                cliente=self.cliente,
                cancha=self.cancha,
                fecha=date(2026, 12, 20),
                hora_inicio=time(23, 0),
                horas=2,
            )

        en_cierre = crear_reserva(
            cliente=self.cliente,
            cancha=self.cancha,
            fecha=date(2026, 12, 20),
            hora_inicio=time(22, 0),
            horas=2,
        )
        self.assertEqual(en_cierre.hora_fin, time(0, 0))

    def test_duracion_valida_y_fuera_de_rango(self):
        validar_duracion_horas(1)
        validar_duracion_horas(2)
        validar_duracion_horas(3)

        for invalida in (0, 4, -1, True, "2"):
            with self.subTest(duracion=invalida):
                with self.assertRaises(ValidationError):
                    validar_duracion_horas(invalida)

    def test_cancha_no_disponible_rechazada(self):
        with self.assertRaises(ValidationError):
            crear_reserva(
                cliente=self.cliente,
                cancha=self.cancha_inactiva,
                fecha=date(2026, 12, 20),
                hora_inicio=time(10, 0),
                horas=1,
            )

    def test_solapamiento_parcial_y_total_rechazados(self):
        with self.assertRaises(ValidationError):
            crear_reserva(
                cliente=self.cliente,
                cancha=self.cancha,
                fecha=date(2026, 12, 20),
                hora_inicio=time(19, 0),
                horas=2,
            )

        with self.assertRaises(ValidationError):
            crear_reserva(
                cliente=self.cliente,
                cancha=self.cancha,
                fecha=date(2026, 12, 20),
                hora_inicio=time(17, 0),
                horas=3,
            )

    def test_horarios_contiguos_y_otra_fecha_permitidos(self):
        antes = crear_reserva(
            cliente=self.cliente,
            cancha=self.cancha,
            fecha=date(2026, 12, 20),
            hora_inicio=time(16, 0),
            horas=2,
        )
        despues = crear_reserva(
            cliente=self.cliente,
            cancha=self.cancha,
            fecha=date(2026, 12, 20),
            hora_inicio=time(20, 0),
            horas=1,
        )
        otro_dia = crear_reserva(
            cliente=self.cliente,
            cancha=self.cancha,
            fecha=date(2026, 12, 21),
            hora_inicio=time(18, 0),
            horas=2,
        )

        self.assertEqual(antes.hora_fin, time(18, 0))
        self.assertEqual(despues.hora_fin, time(21, 0))
        self.assertEqual(otro_dia.fecha, date(2026, 12, 21))

    def test_actualizar_reserva_sin_autocolision_y_validando_choque(self):
        actualizada = actualizar_reserva(
            self.reserva_base,
            cliente=self.cliente,
            cancha=self.cancha,
            fecha=date(2026, 12, 20),
            hora_inicio=time(18, 0),
            horas=3,
            estado=Reserva.ESTADO_PAGADO,
        )
        self.assertEqual(actualizada.hora_fin, time(21, 0))
        self.assertEqual(actualizada.estado, Reserva.ESTADO_PAGADO)

        otra = crear_reserva(
            cliente=self.cliente,
            cancha=self.cancha,
            fecha=date(2026, 12, 20),
            hora_inicio=time(14, 0),
            horas=1,
        )
        with self.assertRaises(ValidationError):
            actualizar_reserva(
                otra,
                cliente=self.cliente,
                cancha=self.cancha,
                fecha=date(2026, 12, 20),
                hora_inicio=time(18, 0),
                horas=1,
                estado=Reserva.ESTADO_RESERVADO,
            )

    def test_vista_crear_rechaza_horario_solapado(self):
        url = reverse("reservas:crear")
        datos = {
            "cliente": self.cliente.pk,
            "cancha": self.cancha.pk,
            "fecha": "2026-12-20",
            "hora_inicio": "19:00",
            "horas": "1",
            "estado": Reserva.ESTADO_RESERVADO,
        }
        response = self.client.post(url, data=datos)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Reserva.objects.count(), 1)
        self.assertTrue(response.context["form"].errors)


class ReservaPublicaViewTest(TestCase):
    """Pruebas del portal público de reservas sin autenticación."""

    def setUp(self):
        self.cliente_existente = Cliente.objects.create(
            nombre="Juan Pérez",
            dni="35111222",
            telefono="221-444-1111",
        )
        self.cancha = CanchaFutbol.objects.create(
            nombre="Cancha Fútbol 5 Norte",
            precio_hora=Decimal("20000.00"),
            estado=True,
            cantidad_jugadores=10,
            es_techada=True,
        )
        self.cancha_inactiva = CanchaBasquet.objects.create(
            nombre="Cancha Básquet Clausurada",
            precio_hora=Decimal("17000.00"),
            estado=False,
            es_techada=True,
        )

    def test_vista_publica_accesible_sin_login(self):
        url = reverse("reservas:publica")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Cancha Fútbol 5 Norte")
        self.assertNotContains(response, "Cancha Básquet Clausurada")

    def test_reserva_publica_crea_cliente_nuevo_y_reserva(self):
        url = reverse("reservas:publica")
        datos = {
            "nombre": "Ana Gómez",
            "dni": "39888777",
            "telefono": "221-555-2222",
            "cancha": self.cancha.pk,
            "fecha": "2026-12-18",
            "hora_inicio": "15:00",
            "horas": "2",
        }
        response = self.client.post(url, data=datos)
        self.assertEqual(response.status_code, 200)

        cliente_creado = Cliente.objects.get(dni="39888777")
        self.assertEqual(cliente_creado.nombre, "Ana Gómez")
        self.assertEqual(Reserva.objects.count(), 1)

        reserva = Reserva.objects.first()
        self.assertEqual(reserva.cliente, cliente_creado)
        self.assertEqual(reserva.estado, Reserva.ESTADO_RESERVADO)
        self.assertEqual(reserva.monto_total, Decimal("40000.00"))

    def test_reserva_publica_reutiliza_cliente_por_dni(self):
        url = reverse("reservas:publica")
        datos = {
            "nombre": "Juan Pérez",
            "dni": "35111222",
            "telefono": "221-444-1111",
            "cancha": self.cancha.pk,
            "fecha": "2026-12-18",
            "hora_inicio": "17:00",
            "horas": "1",
        }
        response = self.client.post(url, data=datos)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Cliente.objects.count(), 1)
        self.assertEqual(Reserva.objects.count(), 1)
        self.assertEqual(
            Reserva.objects.first().cliente, self.cliente_existente
        )

    def test_reserva_publica_rechaza_horario_solapado(self):
        crear_reserva(
            cliente=self.cliente_existente,
            cancha=self.cancha,
            fecha=date(2026, 12, 18),
            hora_inicio=time(18, 0),
            horas=2,
            estado=Reserva.ESTADO_RESERVADO,
        )

        url = reverse("reservas:publica")
        datos = {
            "nombre": "Otro Jugador",
            "dni": "37666555",
            "telefono": "221-333-4444",
            "cancha": self.cancha.pk,
            "fecha": "2026-12-18",
            "hora_inicio": "19:00",
            "horas": "1",
        }
        response = self.client.post(url, data=datos)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Reserva.objects.count(), 1)
        self.assertTrue(response.context["form"].errors)

    def test_reserva_publica_cancha_no_numerica_no_da_error_500(self):
        url = reverse("reservas:publica")
        datos = {
            "nombre": "Test Cancha Invalida",
            "dni": "36111222",
            "telefono": "221-444-9999",
            "cancha": "no-es-numero",
            "fecha": "2026-12-18",
            "hora_inicio": "15:00",
            "horas": "1",
        }
        response = self.client.post(url, data=datos)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Reserva.objects.count(), 0)
        self.assertIn("cancha", response.context["form"].errors)
