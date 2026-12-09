from datetime import datetime, time, timedelta
from io import StringIO

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from clientes.tests import crear_cliente
from servicios.tests import crear_estilista, crear_servicio

from . import servicios as reglas
from .admin import TurnoAdminForm
from .models import Turno


def momento(hora, minutos=0, dias=7):
    """Fecha y hora local dentro de `dias` días (por defecto, en el futuro)."""
    fecha = timezone.localdate() + timedelta(days=dias)
    return timezone.make_aware(datetime.combine(fecha, time(hora, minutos)))


class BaseTurnos(TestCase):
    def setUp(self):
        self.cliente = crear_cliente()
        self.corte = crear_servicio()  # 45 minutos
        self.color = crear_servicio(nombre='Coloración', duracion=90)
        self.laura = crear_estilista(self.corte, self.color)
        self.martin = crear_estilista(self.corte, nombre='Martín', apellido='Ríos')

    def turno(self, fecha_hora, estilista=None, servicio=None, **datos):
        return Turno(
            cliente=self.cliente,
            estilista=estilista or self.laura,
            servicio=servicio or self.corte,
            fecha_hora=fecha_hora,
            **datos,
        )


class ReglaSuperposicionTests(BaseTurnos):
    """Regla 2: el estilista no atiende dos turnos a la vez."""

    def test_turno_superpuesto_es_rechazado(self):
        reglas.guardar_turno(self.turno(momento(10, 0)))  # 10:00 a 10:45
        with self.assertRaises(ValidationError) as error:
            reglas.guardar_turno(self.turno(momento(10, 30)))
        self.assertIn('ya tiene un turno', error.exception.messages[0])

    def test_turno_que_empieza_cuando_termina_el_otro_es_valido(self):
        reglas.guardar_turno(self.turno(momento(10, 0)))
        reglas.guardar_turno(self.turno(momento(10, 45)))
        self.assertEqual(Turno.objects.count(), 2)

    def test_otro_estilista_puede_atender_a_la_misma_hora(self):
        reglas.guardar_turno(self.turno(momento(10, 0)))
        reglas.guardar_turno(self.turno(momento(10, 0), estilista=self.martin))
        self.assertEqual(Turno.objects.count(), 2)

    def test_turno_cancelado_libera_el_horario(self):
        turno = reglas.guardar_turno(self.turno(momento(10, 0)))
        reglas.cambiar_estado(turno, Turno.Estado.CANCELADO)
        reglas.guardar_turno(self.turno(momento(10, 0)))
        self.assertEqual(Turno.objects.filter(estado=Turno.Estado.PENDIENTE).count(), 1)

    def test_reprogramar_no_choca_consigo_mismo(self):
        turno = reglas.guardar_turno(self.turno(momento(10, 0)))
        turno.fecha_hora = momento(10, 15)
        reglas.guardar_turno(turno)
        self.assertEqual(Turno.objects.count(), 1)


class ReglaHorarioTests(BaseTurnos):
    """Regla 1: horario de atención entre las 9 y las 20."""

    def test_antes_de_las_9_es_rechazado(self):
        with self.assertRaises(ValidationError) as error:
            reglas.guardar_turno(self.turno(momento(8, 30)))
        self.assertIn('abre a las 9:00', error.exception.messages[0])

    def test_turno_que_termina_despues_de_las_20_es_rechazado(self):
        # Coloración dura 90 minutos: 19:00 + 90 = 20:30
        with self.assertRaises(ValidationError) as error:
            reglas.guardar_turno(self.turno(momento(19, 0), servicio=self.color))
        self.assertIn('cierra a las 20:00', error.exception.messages[0])

    def test_turno_que_termina_justo_a_las_20_es_valido(self):
        reglas.guardar_turno(self.turno(momento(18, 30), servicio=self.color))
        self.assertEqual(Turno.objects.count(), 1)


class ReglaEstilistaServicioTests(BaseTurnos):
    """Regla 3: el estilista debe estar activo y realizar el servicio."""

    def test_estilista_que_no_realiza_el_servicio(self):
        with self.assertRaises(ValidationError) as error:
            reglas.guardar_turno(self.turno(momento(10), estilista=self.martin, servicio=self.color))
        self.assertIn('no realiza el servicio', error.exception.messages[0])

    def test_estilista_inactivo(self):
        self.laura.activo = False
        self.laura.save()
        with self.assertRaises(ValidationError):
            reglas.guardar_turno(self.turno(momento(10)))


class TurnoValidacionYEstadosTests(BaseTurnos):

    def test_turno_en_el_pasado_es_rechazado(self):
        with self.assertRaises(ValidationError) as error:
            reglas.guardar_turno(self.turno(momento(10, dias=-1)))
        self.assertIn('fecha_hora', error.exception.message_dict)

    def test_estados_siguen_el_orden(self):
        turno = reglas.guardar_turno(self.turno(momento(10)))
        with self.assertRaises(ValidationError):
            reglas.cambiar_estado(turno, Turno.Estado.COMPLETADO)  # falta confirmar
        reglas.cambiar_estado(turno, Turno.Estado.CONFIRMADO)
        self.assertEqual(turno.estado, Turno.Estado.CONFIRMADO)

    def test_no_se_completa_un_turno_futuro(self):
        turno = reglas.guardar_turno(self.turno(momento(10)))
        reglas.cambiar_estado(turno, Turno.Estado.CONFIRMADO)
        with self.assertRaises(ValidationError):
            reglas.cambiar_estado(turno, Turno.Estado.COMPLETADO)

    def test_turno_cancelado_no_se_reactiva(self):
        turno = reglas.guardar_turno(self.turno(momento(10)))
        reglas.cambiar_estado(turno, Turno.Estado.CANCELADO)
        with self.assertRaises(ValidationError):
            reglas.cambiar_estado(turno, Turno.Estado.CONFIRMADO)


class TurnoVistasTests(BaseTurnos):

    def setUp(self):
        super().setUp()
        self.client.force_login(User.objects.create_user('recepcion', password='clave-de-prueba-123'))

    def datos_formulario(self, fecha_hora, **extra):
        datos = {
            'cliente': self.cliente.pk,
            'servicio': self.corte.pk,
            'estilista': self.laura.pk,
            'fecha_hora': timezone.localtime(fecha_hora).strftime('%Y-%m-%dT%H:%M'),
            'observaciones': '',
        }
        datos.update(extra)
        return datos

    def test_alta_de_turno_por_la_web(self):
        respuesta = self.client.post(reverse('turnos:crear'), self.datos_formulario(momento(11)))
        turno = Turno.objects.get()
        self.assertRedirects(respuesta, reverse('turnos:detalle', args=[turno.pk]))

    def test_la_web_muestra_el_error_de_la_regla(self):
        reglas.guardar_turno(self.turno(momento(11)))
        respuesta = self.client.post(reverse('turnos:crear'), self.datos_formulario(momento(11, 15)))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'ya tiene un turno')
        self.assertEqual(Turno.objects.count(), 1)

    def test_confirmar_por_post(self):
        turno = reglas.guardar_turno(self.turno(momento(11)))
        self.client.post(reverse('turnos:cambiar_estado', args=[turno.pk, 'confirmado']))
        turno.refresh_from_db()
        self.assertEqual(turno.estado, Turno.Estado.CONFIRMADO)

    def test_no_se_elimina_un_cliente_con_turnos(self):
        reglas.guardar_turno(self.turno(momento(11)))
        respuesta = self.client.post(reverse('clientes:eliminar', args=[self.cliente.pk]), follow=True)
        self.assertContains(respuesta, 'tiene turnos registrados')
        self.assertTrue(type(self.cliente).objects.filter(pk=self.cliente.pk).exists())

    def test_listado_filtra_por_estado(self):
        reglas.guardar_turno(self.turno(momento(11)))
        respuesta = self.client.get(reverse('turnos:lista'), {'estado': 'cancelado'})
        self.assertContains(respuesta, 'No hay turnos con esos filtros')


class FiltrosInvalidosTests(BaseTurnos):
    """Los filtros del listado llegan por la URL: valores inválidos no deben dar error 500."""

    def setUp(self):
        super().setUp()
        self.client.force_login(User.objects.create_user('recepcion', password='clave-de-prueba-123'))
        reglas.guardar_turno(self.turno(momento(11)))

    def test_filtros_invalidos_se_ignoran(self):
        for parametros in (
            {'fecha': 'abc'},
            {'fecha': '2026-13-45'},
            {'estilista': 'abc'},
            {'estilista': '²'},
            {'estilista': '99999999999999999999999'},
            {'estado': 'inventado'},
            {'cuando': 'nunca'},
        ):
            with self.subTest(parametros=parametros):
                respuesta = self.client.get(reverse('turnos:lista'), parametros)
                self.assertEqual(respuesta.status_code, 200)
                self.assertEqual(len(respuesta.context['turno_list']), 1)

    def test_filtros_validos_siguen_funcionando(self):
        fecha = timezone.localtime(momento(11)).date().isoformat()
        respuesta = self.client.get(reverse('turnos:lista'), {'fecha': fecha, 'estilista': self.laura.pk})
        self.assertEqual(len(respuesta.context['turno_list']), 1)
        respuesta = self.client.get(reverse('turnos:lista'), {'estilista': self.martin.pk})
        self.assertEqual(len(respuesta.context['turno_list']), 0)


class AdminReglasTests(BaseTurnos):
    """El admin aplica las mismas reglas de negocio que el sitio."""

    def datos(self, fecha_hora, **extra):
        datos = {
            'cliente': self.cliente.pk,
            'estilista': self.laura.pk,
            'servicio': self.corte.pk,
            'fecha_hora': timezone.localtime(fecha_hora).strftime('%Y-%m-%d %H:%M'),
            'estado': Turno.Estado.PENDIENTE,
            'observaciones': '',
        }
        datos.update(extra)
        return datos

    def test_admin_rechaza_turno_fuera_de_horario(self):
        form = TurnoAdminForm(data=self.datos(momento(22)))
        self.assertFalse(form.is_valid())
        self.assertIn('cierra a las 20:00', str(form.non_field_errors()))

    def test_admin_rechaza_turno_superpuesto(self):
        reglas.guardar_turno(self.turno(momento(10)))
        form = TurnoAdminForm(data=self.datos(momento(10, 15)))
        self.assertFalse(form.is_valid())
        self.assertIn('ya tiene un turno', str(form.non_field_errors()))

    def test_admin_rechaza_volver_de_completado_a_pendiente(self):
        turno = Turno.objects.create(
            cliente=self.cliente, estilista=self.laura, servicio=self.corte,
            fecha_hora=momento(10, dias=-1), estado=Turno.Estado.COMPLETADO,
        )
        form = TurnoAdminForm(data=self.datos(turno.fecha_hora), instance=turno)
        self.assertFalse(form.is_valid())
        self.assertIn('no puede pasar a pendiente', str(form.non_field_errors()))

    def test_admin_acepta_turno_valido_y_permite_editar_observaciones(self):
        form = TurnoAdminForm(data=self.datos(momento(10)))
        self.assertTrue(form.is_valid(), form.errors)
        turno = form.save()
        form = TurnoAdminForm(data=self.datos(momento(10), observaciones='Trae foto'), instance=turno)
        self.assertTrue(form.is_valid(), form.errors)

    def test_pagina_del_admin_muestra_el_error(self):
        reglas.guardar_turno(self.turno(momento(10)))
        self.client.force_login(User.objects.create_superuser('admin', password='clave-de-prueba-123'))
        local = timezone.localtime(momento(10, 15))
        respuesta = self.client.post(reverse('admin:turnos_turno_add'), {
            'cliente': self.cliente.pk, 'estilista': self.laura.pk, 'servicio': self.corte.pk,
            'fecha_hora_0': local.strftime('%Y-%m-%d'), 'fecha_hora_1': local.strftime('%H:%M'),
            'estado': Turno.Estado.PENDIENTE, 'observaciones': '',
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'ya tiene un turno')
        self.assertEqual(Turno.objects.count(), 1)


class CargarDemoTests(TestCase):

    def test_cargar_demo_crea_datos_y_es_repetible(self):
        call_command('cargar_demo', stdout=StringIO())
        cantidad = Turno.objects.count()
        self.assertGreater(cantidad, 0)
        call_command('cargar_demo', stdout=StringIO())
        self.assertEqual(Turno.objects.count(), cantidad)
        self.assertTrue(User.objects.filter(username='recepcion').exists())
