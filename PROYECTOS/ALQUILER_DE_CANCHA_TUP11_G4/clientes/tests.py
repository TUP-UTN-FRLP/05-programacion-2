"""Pruebas unitarias y de vistas para la aplicación clientes."""

from datetime import time, timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from canchas.models import CanchaBasquet
from clientes.models import Cliente
from clientes.validaciones import validar_dni, validar_nombre, validar_telefono
from reservas.models import Reserva


class ValidacionesClienteTest(TestCase):
    """Pruebas de las funciones de validación en clientes.validaciones."""

    def test_validar_nombre_valido(self):
        validar_nombre("Juan Pérez")
        validar_nombre("  María   José  ")
        validar_nombre("Jean-Luc O'Connor")

    def test_validar_nombre_invalido(self):
        with self.assertRaises(ValidationError):
            validar_nombre(12345)

        with self.assertRaises(ValidationError):
            validar_nombre("  Jo  ")

        with self.assertRaises(ValidationError):
            validar_nombre("Juan123")

        with self.assertRaises(ValidationError):
            validar_nombre("Juan_Perez")

    def test_validar_telefono_valido(self):
        validar_telefono("221-555-1234")
        validar_telefono("+54 9 221 555 1234")
        validar_telefono("1122334455")

    def test_validar_telefono_invalido(self):
        with self.assertRaises(ValidationError):
            validar_telefono(2215551234)

        with self.assertRaises(ValidationError):
            validar_telefono("   ")

        with self.assertRaises(ValidationError):
            validar_telefono("(221) 555-1234")

        with self.assertRaises(ValidationError):
            validar_telefono("12345")

        with self.assertRaises(ValidationError):
            validar_telefono("221-ABC-1234")

    def test_validar_dni_valido(self):
        validar_dni("1234567")
        validar_dni("  35123456  ")

    def test_validar_dni_invalido(self):
        with self.assertRaises(ValidationError):
            validar_dni(35123456)

        with self.assertRaises(ValidationError):
            validar_dni("123456")

        with self.assertRaises(ValidationError):
            validar_dni("123456789")

        with self.assertRaises(ValidationError):
            validar_dni("35.123.456")

        with self.assertRaises(ValidationError):
            validar_dni("3512345A")


class ClienteCrudViewsTest(TestCase):
    """Pruebas de integración del CRUD de clientes."""

    def setUp(self):
        User = get_user_model()
        self.usuario = User.objects.create_user(
            username="admin_test",
            password="Password123!",
        )
        self.client.force_login(self.usuario)
        self.cliente = Cliente.objects.create(
            nombre="Lucas Gómez",
            dni="30111222",
            telefono="221-444-5566",
        )

    def test_lista_clientes(self):
        url = reverse("clientes:lista")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Lucas Gómez")

    def test_detalle_cliente(self):
        url = reverse("clientes:detalle", kwargs={"pk": self.cliente.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "30111222")

    def test_crear_cliente_valido(self):
        url = reverse("clientes:crear")
        datos = {
            "nombre": "  Sofía   Martínez  ",
            "dni": "32987654",
            "telefono": "221 666 7788",
        }
        response = self.client.post(url, data=datos)
        self.assertEqual(response.status_code, 302)

        creado = Cliente.objects.get(dni="32987654")
        self.assertEqual(creado.nombre, "Sofía Martínez")
        self.assertRedirects(
            response, reverse("clientes:detalle", kwargs={"pk": creado.pk})
        )

    def test_crear_cliente_invalido(self):
        url = reverse("clientes:crear")
        datos = {
            "nombre": "A",
            "dni": "123",
            "telefono": "abc",
        }
        response = self.client.post(url, data=datos)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Cliente.objects.count(), 1)
        self.assertContains(
            response, "El nombre debe tener al menos 3 caracteres."
        )

    def test_crear_cliente_dni_duplicado(self):
        url = reverse("clientes:crear")
        datos = {
            "nombre": "Otro Cliente",
            "dni": "30111222",
            "telefono": "221-999-0000",
        }
        response = self.client.post(url, data=datos)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Cliente.objects.count(), 1)

    def test_editar_cliente_valido(self):
        url = reverse("clientes:editar", kwargs={"pk": self.cliente.pk})
        datos = {
            "nombre": "Lucas Gómez Editado",
            "dni": "30111222",
            "telefono": "221-111-2222",
        }
        response = self.client.post(url, data=datos)
        self.assertEqual(response.status_code, 302)

        self.cliente.refresh_from_db()
        self.assertEqual(self.cliente.nombre, "Lucas Gómez Editado")
        self.assertEqual(self.cliente.telefono, "221-111-2222")

    def test_eliminar_cliente_flujo_completo(self):
        url = reverse("clientes:eliminar", kwargs={"pk": self.cliente.pk})

        response_get = self.client.get(url)
        self.assertEqual(response_get.status_code, 200)
        self.assertEqual(Cliente.objects.count(), 1)

        response_post = self.client.post(url)
        self.assertEqual(response_post.status_code, 302)
        self.assertEqual(Cliente.objects.count(), 0)
        self.assertRedirects(response_post, reverse("clientes:lista"))

    def test_acceso_sin_login_redirige_a_iniciar_sesion(self):
        self.client.logout()
        response = self.client.get(reverse("clientes:lista"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("iniciar_sesion"), response["Location"])

    def test_eliminar_cliente_elimina_activas_y_conserva_historicas(self):
        cancha = CanchaBasquet.objects.create(
            nombre="Cancha Básquet Test",
            precio_hora=15000,
            estado=True,
            es_techada=True,
        )
        hoy = timezone.localdate()
        fecha_historica = hoy - timedelta(days=5)
        fecha_activa = hoy + timedelta(days=3)

        reserva_historica = Reserva.objects.create(
            cliente=self.cliente,
            cancha=cancha,
            fecha=fecha_historica,
            hora_inicio=time(10, 0),
            horas=1,
            estado=Reserva.ESTADO_PAGADO,
        )
        reserva_activa = Reserva.objects.create(
            cliente=self.cliente,
            cancha=cancha,
            fecha=fecha_activa,
            hora_inicio=time(18, 0),
            horas=2,
            estado=Reserva.ESTADO_RESERVADO,
        )

        url = reverse("clientes:eliminar", kwargs={"pk": self.cliente.pk})
        response_get = self.client.get(url)
        self.assertEqual(response_get.status_code, 200)
        self.assertContains(
            response_get, "reservas activas" if False else "activa(s)")
        self.assertContains(response_get, "histórica(s)")

        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse("clientes:lista"))
        self.assertFalse(Cliente.objects.filter(pk=self.cliente.pk).exists())

        # La reserva activa se elimina; la histórica queda con cliente=None
        self.assertFalse(Reserva.objects.filter(pk=reserva_activa.pk).exists())
        reserva_historica.refresh_from_db()
        self.assertIsNone(reserva_historica.cliente)
        self.assertEqual(Reserva.objects.count(), 1)
