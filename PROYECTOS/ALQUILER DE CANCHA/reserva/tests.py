from datetime import time, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from cancha.models import Cancha
from cliente.models import Cliente
from geografia.models import Ciudad, Pais, Provincia, Sede

from .models import Reserva


def crear_datos_base():
    pais = Pais.objects.create(nombre="Argentina")
    provincia = Provincia.objects.create(nombre="Buenos Aires", pais=pais)
    ciudad = Ciudad.objects.create(
        nombre="La Plata",
        cod_postal="1900",
        provincia=provincia,
    )
    sede = Sede.objects.create(
        nombre="Sede Central",
        direccion="Calle 123",
        ciudad=ciudad,
    )
    cliente = Cliente.objects.create(
        nombre="Ana",
        apellido="Gomez",
        telefono="2211234567",
        dni="12345678",
    )
    cancha = Cancha.objects.create(
        numero_cancha=1,
        deporte="Futbol",
        cantidad_jugadores=10,
        precio=Decimal("1000.00"),
        descripcion="Cancha de prueba",
        sede=sede,
    )
    return cliente, cancha


class ReservaModelTest(TestCase):
    def setUp(self):
        self.cliente, self.cancha = crear_datos_base()
        self.fecha = timezone.localdate() + timedelta(days=1)

    def crear_reserva(self, **kwargs):
        datos = {
            "cliente": self.cliente,
            "cancha": self.cancha,
            "fecha": self.fecha,
            "hora_inicio": time(18, 0),
            "hora_fin": time(19, 0),
            "estado": Reserva.Estado.PENDIENTE,
        }
        datos.update(kwargs)
        return Reserva.objects.create(**datos)

    def test_crear_reserva_valida(self):
        reserva = self.crear_reserva()
        self.assertEqual(reserva.estado, Reserva.Estado.PENDIENTE)
        self.assertEqual(reserva.duracion_horas, 1)

    def test_no_permite_fecha_pasada(self):
        with self.assertRaises(ValidationError):
            self.crear_reserva(fecha=timezone.localdate() - timedelta(days=1))

    def test_no_permite_hora_inicio_antes_de_apertura(self):
        with self.assertRaises(ValidationError):
            self.crear_reserva(hora_inicio=time(9, 0), hora_fin=time(10, 0))

    def test_no_permite_hora_fin_despues_de_cierre(self):
        with self.assertRaises(ValidationError):
            self.crear_reserva(hora_inicio=time(21, 0), hora_fin=time(22, 30))

    def test_no_permite_hora_fin_menor_o_igual_a_inicio(self):
        with self.assertRaises(ValidationError):
            self.crear_reserva(hora_inicio=time(19, 0), hora_fin=time(19, 0))

    def test_no_permite_solapamiento(self):
        self.crear_reserva(hora_inicio=time(18, 0), hora_fin=time(19, 0))

        with self.assertRaises(ValidationError):
            self.crear_reserva(hora_inicio=time(18, 30), hora_fin=time(19, 30))

    def test_permite_reserva_despues_de_otra(self):
        self.crear_reserva(hora_inicio=time(18, 0), hora_fin=time(19, 0))
        reserva = self.crear_reserva(hora_inicio=time(19, 0), hora_fin=time(20, 0))
        self.assertIsNotNone(reserva.pk)

    def test_reserva_cancelada_no_bloquea_horario(self):
        self.crear_reserva(
            hora_inicio=time(18, 0),
            hora_fin=time(19, 0),
            estado=Reserva.Estado.CANCELADA,
        )

        reserva = self.crear_reserva(hora_inicio=time(18, 0), hora_fin=time(19, 0))
        self.assertIsNotNone(reserva.pk)

    def test_reserva_completada_no_bloquea_horario(self):
        self.crear_reserva(
            hora_inicio=time(18, 0),
            hora_fin=time(19, 0),
            estado=Reserva.Estado.COMPLETADA,
        )

        reserva = self.crear_reserva(hora_inicio=time(18, 0), hora_fin=time(19, 0))
        self.assertIsNotNone(reserva.pk)

class ReservaViewsTest(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        staff = get_user_model().objects.create_user('staff', password='x', is_staff=True)
        self.client.force_login(staff)

        self.cliente, self.cancha = crear_datos_base()
        self.fecha = timezone.localdate() + timedelta(days=1)

        self.reserva = Reserva.objects.create(
            cliente=self.cliente,
            cancha=self.cancha,
            fecha=self.fecha,
            hora_inicio=time(20, 0),
            hora_fin=time(21, 0),
            estado=Reserva.Estado.PENDIENTE,
        )

    def test_listado_reservas(self):
        response = self.client.get(reverse("reserva:reserva_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Reservas")

    def test_detalle_reserva(self):
        response = self.client.get(
            reverse("reserva:reserva_detail", kwargs={"pk": self.reserva.pk})
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Detalle de reserva")

    def test_crear_reserva_desde_vista(self):
        response = self.client.post(
            reverse("reserva:reserva_create"),
            {
                "cliente": self.cliente.pk,
                "cancha": self.cancha.pk,
                "fecha": self.fecha.isoformat(),
                "turno": "10:00",
                "estado": Reserva.Estado.PENDIENTE,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Reserva.objects.count(), 2)

    def test_crear_reserva_solapada_muestra_error(self):
        """self.reserva ya ocupa el turno de las 20:00 ese día; no debe poder repetirse."""
        response = self.client.post(
            reverse("reserva:reserva_create"),
            {
                "cliente": self.cliente.pk,
                "cancha": self.cancha.pk,
                "fecha": self.fecha.isoformat(),
                "turno": "20:00",
                "estado": Reserva.Estado.PENDIENTE,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Reserva.objects.count(), 1)

    def test_editar_reserva_desde_vista(self):
        response = self.client.post(
            reverse("reserva:reserva_update", kwargs={"pk": self.reserva.pk}),
            {
                "cliente": self.cliente.pk,
                "cancha": self.cancha.pk,
                "fecha": self.fecha.isoformat(),
                "turno": "21:00",
                "estado": Reserva.Estado.CONFIRMADA,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.reserva.refresh_from_db()
        self.assertEqual(self.reserva.estado, Reserva.Estado.CONFIRMADA)
        self.assertEqual(self.reserva.hora_inicio, time(21, 0))
        self.assertEqual(self.reserva.hora_fin, time(22, 0))

    def test_editar_reserva_mantiene_su_propio_turno_disponible(self):
        """Al editar sin cambiar el turno, su propio horario no debe aparecer como ocupado."""
        response = self.client.get(reverse("reserva:reserva_update", kwargs={"pk": self.reserva.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertIn(time(20, 0), response.context["turnos"])
        self.assertNotIn(time(20, 0), response.context["ocupados"])
        self.assertEqual(response.context["turno_actual"], time(20, 0))

    def test_eliminar_reserva_desde_vista(self):
        response = self.client.post(
            reverse("reserva:reserva_delete", kwargs={"pk": self.reserva.pk})
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Reserva.objects.filter(pk=self.reserva.pk).exists())

    def test_confirmar_reserva(self):
        response = self.client.post(
            reverse("reserva:reserva_confirmar", kwargs={"pk": self.reserva.pk})
        )

        self.assertEqual(response.status_code, 302)
        self.reserva.refresh_from_db()
        self.assertEqual(self.reserva.estado, Reserva.Estado.CONFIRMADA)

    def test_cancelar_reserva(self):
        response = self.client.post(
            reverse("reserva:reserva_cancelar", kwargs={"pk": self.reserva.pk})
        )

        self.assertEqual(response.status_code, 302)
        self.reserva.refresh_from_db()
        self.assertEqual(self.reserva.estado, Reserva.Estado.CANCELADA)

    def test_completar_reserva_confirmada(self):
        self.reserva.estado = Reserva.Estado.CONFIRMADA
        self.reserva.save()

        response = self.client.post(
            reverse("reserva:reserva_completar", kwargs={"pk": self.reserva.pk})
        )

        self.assertEqual(response.status_code, 302)
        self.reserva.refresh_from_db()
        self.assertEqual(self.reserva.estado, Reserva.Estado.COMPLETADA)

    def test_filtro_por_estado(self):
        Reserva.objects.create(
            cliente=self.cliente,
            cancha=self.cancha,
            fecha=self.fecha,
            hora_inicio=time(10, 0),
            hora_fin=time(11, 0),
            estado=Reserva.Estado.CANCELADA,
        )

        response = self.client.get(
            reverse("reserva:reserva_list"),
            {"estado": Reserva.Estado.CANCELADA},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["reservas"]), 1)


class AutoservicioClienteTests(TestCase):
    """Un cliente logueado ve y crea únicamente sus propias reservas."""

    def setUp(self):
        from django.contrib.auth import get_user_model

        self.cliente, self.cancha = crear_datos_base()
        self.usuario = get_user_model().objects.create_user("ana", password="x")
        self.cliente.usuario = self.usuario
        self.cliente.save()

        self.otro_cliente = Cliente.objects.create(
            nombre="Luis", apellido="Perez", telefono="2217654321", dni="87654321",
        )
        self.fecha = timezone.localdate() + timedelta(days=1)

        self.mi_reserva = Reserva.objects.create(
            cliente=self.cliente, cancha=self.cancha, fecha=self.fecha,
            hora_inicio=time(10, 0), hora_fin=time(11, 0),
        )
        Reserva.objects.create(
            cliente=self.otro_cliente, cancha=self.cancha, fecha=self.fecha,
            hora_inicio=time(14, 0), hora_fin=time(15, 0),
        )

    def test_anonimo_no_puede_ver_mis_reservas(self):
        r = self.client.get(reverse("reserva:mis_reservas"))
        self.assertEqual(r.status_code, 302)

    def test_solo_ve_sus_propias_reservas(self):
        self.client.force_login(self.usuario)
        r = self.client.get(reverse("reserva:mis_reservas"))
        self.assertEqual(list(r.context["reservas"]), [self.mi_reserva])

    def test_muestra_los_turnos_disponibles_y_ocupados(self):
        self.client.force_login(self.usuario)
        r = self.client.get(reverse("reserva:reserva_create_cliente"), {
            "cancha": self.cancha.pk, "fecha": str(self.fecha),
        })
        self.assertIn(time(10, 0), r.context["turnos"])
        self.assertIn(time(10, 0), r.context["ocupados"])
        self.assertNotIn(time(18, 0), r.context["ocupados"])

    def test_crear_reserva_propia_por_turno(self):
        self.client.force_login(self.usuario)
        r = self.client.post(reverse("reserva:reserva_create_cliente"), {
            "cancha": self.cancha.pk,
            "fecha": str(self.fecha + timedelta(days=1)),
            "turno": "18:00",
        })
        self.assertRedirects(r, reverse("reserva:mis_reservas"))
        nueva = Reserva.objects.exclude(pk__in=[self.mi_reserva.pk]).get(
            fecha=self.fecha + timedelta(days=1)
        )
        self.assertEqual(nueva.cliente, self.cliente)
        self.assertEqual(nueva.hora_inicio, time(18, 0))
        self.assertEqual(nueva.hora_fin, time(19, 0))
        self.assertEqual(nueva.estado, Reserva.Estado.PENDIENTE)

    def test_no_deja_elegir_un_turno_ya_ocupado(self):
        self.client.force_login(self.usuario)
        r = self.client.post(reverse("reserva:reserva_create_cliente"), {
            "cancha": self.cancha.pk,
            "fecha": str(self.fecha),
            "turno": "10:00",
        }, follow=True)
        self.assertContains(r, "Elegí un turno disponible.")

    def test_usuario_sin_cliente_asociado_no_puede_reservar(self):
        from django.contrib.auth import get_user_model
        huerfano = get_user_model().objects.create_user("sincliente", password="x")
        self.client.force_login(huerfano)
        r = self.client.get(reverse("reserva:reserva_create_cliente"))
        self.assertRedirects(r, reverse("inicio"))
