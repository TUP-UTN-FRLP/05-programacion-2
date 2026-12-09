"""Pruebas unitarias y de vistas para la aplicación canchas."""

from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from canchas.models import Cancha, CanchaBasquet, CanchaFutbol
from canchas.validaciones import (
    validar_cantidad_jugadores_futbol,
    validar_nombre_cancha,
    validar_precio_hora,
)

from django.contrib.auth import get_user_model
from clientes.models import Cliente
from reservas.models import Reserva
from datetime import date, time


class ValidacionesCanchaTest(TestCase):
    """Pruebas de las funciones de validación en canchas.validaciones."""

    def test_validar_nombre_cancha_valido(self):
        validar_nombre_cancha("Cancha 1")
        validar_nombre_cancha("  Estadio   Central - Norte  ")

    def test_validar_nombre_cancha_invalido(self):
        with self.assertRaises(ValidationError):
            validar_nombre_cancha(123)

        with self.assertRaises(ValidationError):
            validar_nombre_cancha("  C1  ")

        with self.assertRaises(ValidationError):
            validar_nombre_cancha("Cancha_1@")

    def test_validar_precio_hora_valido(self):
        validar_precio_hora(Decimal("15000.00"))
        validar_precio_hora(Decimal("0.01"))

    def test_validar_precio_hora_invalido(self):
        with self.assertRaises(ValidationError):
            validar_precio_hora(Decimal("0"))

        with self.assertRaises(ValidationError):
            validar_precio_hora(Decimal("-500.00"))

        with self.assertRaises(ValidationError):
            validar_precio_hora(None)

    def test_validar_cantidad_jugadores_futbol_valido(self):
        validar_cantidad_jugadores_futbol(10)
        validar_cantidad_jugadores_futbol(14)
        validar_cantidad_jugadores_futbol(22)

    def test_validar_cantidad_jugadores_futbol_invalido(self):
        with self.assertRaises(ValidationError):
            validar_cantidad_jugadores_futbol(True)

        with self.assertRaises(ValidationError):
            validar_cantidad_jugadores_futbol(8)

        with self.assertRaises(ValidationError):
            validar_cantidad_jugadores_futbol(11)

        with self.assertRaises(ValidationError):
            validar_cantidad_jugadores_futbol(24)


class CanchaHerenciaModelTest(TestCase):
    """Pruebas de herencia entre Cancha, CanchaBasquet y CanchaFutbol."""

    def test_propiedades_subclases(self):
        basquet = CanchaBasquet.objects.create(
            nombre="Cancha Básquet 1",
            precio_hora=Decimal("18000.00"),
            estado=True,
        )
        futbol = CanchaFutbol.objects.create(
            nombre="Cancha Fútbol 5",
            precio_hora=Decimal("20000.00"),
            estado=False,
            cantidad_jugadores=10,
        )

        cancha_padre_basquet = Cancha.objects.get(pk=basquet.pk)
        cancha_padre_futbol = Cancha.objects.get(pk=futbol.pk)

        self.assertEqual(cancha_padre_basquet.tipo_deporte, "Básquet")
        self.assertEqual(cancha_padre_basquet.capacidad_jugadores, 10)

        self.assertEqual(cancha_padre_futbol.tipo_deporte, "Fútbol")
        self.assertEqual(cancha_padre_futbol.capacidad_jugadores, 10)


class CanchaCrudViewsTest(TestCase):
    """Pruebas de integración del CRUD de canchas."""

    def setUp(self):
        User = get_user_model()
        self.usuario = User.objects.create_user(
            username="admin_test",
            password="Password123!",
        )
        self.client.force_login(self.usuario)

        self.cancha_basquet = CanchaBasquet.objects.create(
            nombre="Arena Básquet",
            precio_hora=Decimal("16000.00"),
            estado=True,
        )

    def test_lista_canchas(self):
        url = reverse("canchas:lista")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Arena Básquet")
        self.assertContains(response, "Básquet")

    def test_detalle_cancha(self):
        url = reverse("canchas:detalle", kwargs={"pk": self.cancha_basquet.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Arena Básquet")
        self.assertContains(response, "10 jugadores")

    def test_crear_cancha_basquet_valida(self):
        url = reverse("canchas:crear")
        datos = {
            "tipo_deporte": "basquet",
            "nombre": "  Cancha   Básquet 2  ",
            "precio_hora": "17500.00",
            "estado": "on",
        }
        response = self.client.post(url, data=datos)
        self.assertEqual(response.status_code, 302)

        creada = CanchaBasquet.objects.get(nombre="Cancha Básquet 2")
        self.assertEqual(creada.capacidad_jugadores, 10)
        self.assertTrue(creada.estado)
        self.assertTrue(creada.es_techada)

    def test_crear_cancha_futbol_valida(self):
        url = reverse("canchas:crear")
        datos = {
            "tipo_deporte": "futbol",
            "nombre": "Cancha Fútbol 7",
            "precio_hora": "24000.00",
            "cantidad_jugadores": "14",
            "es_techada": "false",
            "estado": "on",
        }
        response = self.client.post(url, data=datos)
        self.assertEqual(response.status_code, 302)

        creada = CanchaFutbol.objects.get(nombre="Cancha Fútbol 7")
        self.assertEqual(creada.cantidad_jugadores, 14)
        self.assertEqual(creada.tipo_deporte, "Fútbol")
        self.assertFalse(creada.es_techada)

    def test_crear_cancha_futbol_sin_jugadores_invalida(self):
        url = reverse("canchas:crear")
        datos = {
            "tipo_deporte": "futbol",
            "nombre": "Cancha Sin Jugadores",
            "precio_hora": "20000.00",
            "estado": "on",
        }
        response = self.client.post(url, data=datos)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Cancha.objects.count(), 1)
        self.assertContains(
            response,
            "Debés indicar la cantidad de jugadores para una cancha de Fútbol",
        )

    def test_crear_cancha_futbol_sin_techo_invalida(self):
        url = reverse("canchas:crear")
        datos = {
            "tipo_deporte": "futbol",
            "nombre": "Cancha Fútbol Sin Techo",
            "precio_hora": "22000.00",
            "cantidad_jugadores": "10",
            "estado": "on",
        }
        response = self.client.post(url, data=datos)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Cancha.objects.count(), 1)
        self.assertContains(
            response,
            "Debés indicar si la cancha de fútbol es techada o no.",
        )

    def test_crear_cancha_nombre_duplicado(self):
        url = reverse("canchas:crear")
        datos = {
            "tipo_deporte": "basquet",
            "nombre": "arena básquet",
            "precio_hora": "15000.00",
            "estado": "on",
        }
        response = self.client.post(url, data=datos)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Cancha.objects.count(), 1)
        self.assertContains(
            response,
            "Ya existe una cancha registrada con ese nombre.",
        )

    def test_editar_cancha_valida(self):
        url = reverse("canchas:editar", kwargs={"pk": self.cancha_basquet.pk})
        datos = {
            "nombre": "Arena Básquet Renovada",
            "precio_hora": "19500.00",
            "es_techada": "false",
        }
        response = self.client.post(url, data=datos)
        self.assertEqual(response.status_code, 302)

        self.cancha_basquet.refresh_from_db()
        self.assertEqual(self.cancha_basquet.nombre, "Arena Básquet Renovada")
        self.assertEqual(self.cancha_basquet.precio_hora, Decimal("19500.00"))
        self.assertFalse(self.cancha_basquet.estado)
        self.assertFalse(self.cancha_basquet.es_techada)

    def test_eliminar_cancha_flujo_completo(self):
        url = reverse(
            "canchas:eliminar", kwargs={"pk": self.cancha_basquet.pk})

        response_get = self.client.get(url)
        self.assertEqual(response_get.status_code, 200)
        self.assertEqual(Cancha.objects.count(), 1)

        response_post = self.client.post(url)
        self.assertEqual(response_post.status_code, 302)
        self.assertEqual(Cancha.objects.count(), 0)
        self.assertRedirects(response_post, reverse("canchas:lista"))

    def test_acceso_sin_login_redirige_a_iniciar_sesion(self):
        self.client.logout()
        response = self.client.get(reverse("canchas:lista"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("iniciar_sesion"), response["Location"])

    def test_eliminar_cancha_con_reservas_asociadas(self):
        cliente = Cliente.objects.create(
            nombre="Cliente Cancha Test",
            dni="31222333",
            telefono="221-400-9988",
        )
        Reserva.objects.create(
            cliente=cliente,
            cancha=self.cancha_basquet,
            fecha=date(2026, 12, 20),
            hora_inicio=time(11, 0),
            horas=2,
            estado=Reserva.ESTADO_RESERVADO,
        )

        url = reverse(
            "canchas:eliminar", kwargs={"pk": self.cancha_basquet.pk}
        )
        response = self.client.post(url)

        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("canchas:lista"))
        self.assertFalse(
            Cancha.objects.filter(pk=self.cancha_basquet.pk).exists()
        )
        self.assertEqual(Reserva.objects.count(), 0)
