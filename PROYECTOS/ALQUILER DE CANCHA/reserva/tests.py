import uuid
from datetime import time, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from cancha.models import Cancha
from cliente.models import Cliente

from .models import Reserva


def crear_instancia(model, **overrides):
    kwargs = {}

    for field in model._meta.fields:
        if field.name in overrides:
            continue
        if field.auto_created:
            continue
        if field.has_default():
            continue
        if field.null:
            continue
        if getattr(field, "blank", False):
            continue

        if field.is_relation:
            kwargs[field.name] = crear_instancia(field.related_model)
        elif isinstance(field, models.EmailField):
            kwargs[field.name] = f"test{uuid.uuid4().hex[:8]}@example.com"
        elif isinstance(field, models.CharField):
            valor = f"Test-{uuid.uuid4().hex[:6]}"
            kwargs[field.name] = valor[: field.max_length]
        elif isinstance(field, models.TextField):
            kwargs[field.name] = "Texto de prueba"
        elif isinstance(field, models.DecimalField):
            kwargs[field.name] = Decimal("1000.00")
        elif isinstance(field, models.FloatField):
            kwargs[field.name] = 1.0
        elif isinstance(field, models.IntegerField):
            kwargs[field.name] = 1
        elif isinstance(field, models.BooleanField):
            kwargs[field.name] = True
        elif isinstance(field, models.DateTimeField):
            kwargs[field.name] = timezone.now()
        elif isinstance(field, models.DateField):
            kwargs[field.name] = timezone.localdate()
        elif isinstance(field, models.TimeField):
            kwargs[field.name] = time(10, 0)

    kwargs.update(overrides)
    return model.objects.create(**kwargs)


class ReservaModelTest(TestCase):
    def setUp(self):
        self.cliente = crear_instancia(Cliente)
        self.cancha = crear_instancia(Cancha)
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
        self.cliente = crear_instancia(Cliente)
        self.cancha = crear_instancia(Cancha)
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
                "hora_inicio": "10:00",
                "hora_fin": "11:00",
                "estado": Reserva.Estado.PENDIENTE,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Reserva.objects.count(), 2)

    def test_crear_reserva_solapada_muestra_error(self):
        response = self.client.post(
            reverse("reserva:reserva_create"),
            {
                "cliente": self.cliente.pk,
                "cancha": self.cancha.pk,
                "fecha": self.fecha.isoformat(),
                "hora_inicio": "20:30",
                "hora_fin": "21:30",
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
                "hora_inicio": "20:00",
                "hora_fin": "22:00",
                "estado": Reserva.Estado.CONFIRMADA,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.reserva.refresh_from_db()
        self.assertEqual(self.reserva.estado, Reserva.Estado.CONFIRMADA)
        self.assertEqual(self.reserva.hora_fin, time(22, 0))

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
