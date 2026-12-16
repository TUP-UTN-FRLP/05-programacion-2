from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Duenio, PersonaFisica, PersonaJuridica


class ListadoDueniosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(
            username='staff', password='1234', is_staff=True
        )
        cls.activo = PersonaFisica.objects.create(
            nombre='Romina', apellido='Gaitani', dni='12312312',
            cuit_cuil='27123123127', fecha_nacimiento=date(1990, 1, 1),
        )
        cls.suspendido = PersonaFisica.objects.create(
            nombre='Carlos', apellido='Benitez', dni='22222222',
            cuit_cuil='20222222223', fecha_nacimiento=date(1985, 5, 5),
            activo=False, fecha_suspension=timezone.now(),
            motivo_suspension=Duenio.MotivoSuspension.BAJA_VOLUNTARIA,
        )

    def setUp(self):
        self.client.force_login(self.staff)
    
    def pks(self, respuesta):
        return [d.pk for d in respuesta.context['duenios']]

    def test_sin_filtro_muestra_todos(self):
        respuesta = self.client.get(reverse('duenios:lista'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertCountEqual(self.pks(respuesta), [self.activo.pk, self.suspendido.pk])

    def test_filtro_activos(self):
        respuesta = self.client.get(reverse('duenios:lista'), {'estado': 'activos'})
        self.assertEqual(self.pks(respuesta), [self.activo.pk])

    def test_filtro_suspendidos(self):
        respuesta = self.client.get(reverse('duenios:lista'), {'estado': 'suspendidos'})
        self.assertEqual(self.pks(respuesta), [self.suspendido.pk])

    def test_buscador_por_apellido(self):
        respuesta = self.client.get(reverse('duenios:lista'), {'q': 'Gaitani'})
        self.assertEqual(self.pks(respuesta), [self.activo.pk])

    def test_buscador_combinado_con_filtro(self):
        # 'Benitez' existe, pero está suspendido: con estado=activos no debe aparecer
        respuesta = self.client.get(
            reverse('duenios:lista'), {'q': 'Benitez', 'estado': 'activos'}
        )
        self.assertEqual(self.pks(respuesta), [])    

class SuspensionDueniosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(
            username='staff', password='1234', is_staff=True
        )
        cls.duenio = PersonaFisica.objects.create(
            nombre='Romina', apellido='Gaitani', dni='12312312',
            cuit_cuil='27123123127', fecha_nacimiento=date(1990, 1, 1),
        )
        cls.detalle = reverse('duenios:detalle', args=[cls.duenio.pk])
        cls.url_suspender = reverse('duenios:suspender', args=[cls.duenio.pk])
        cls.url_reactivar = reverse('duenios:reactivar', args=[cls.duenio.pk])

    def setUp(self):
        self.client.force_login(self.staff)

    def suspender_directo(self):
        self.duenio.activo = False
        self.duenio.fecha_suspension = timezone.now()
        self.duenio.motivo_suspension = Duenio.MotivoSuspension.BAJA_VOLUNTARIA
        self.duenio.save()

    def test_suspender_con_motivo(self):
        motivo = Duenio.MotivoSuspension.BAJA_VOLUNTARIA
        respuesta = self.client.post(self.url_suspender, {'motivo': motivo})
        self.assertRedirects(respuesta, self.detalle)
        self.duenio.refresh_from_db()
        self.assertFalse(self.duenio.activo)
        self.assertIsNotNone(self.duenio.fecha_suspension)
        self.assertEqual(self.duenio.motivo_suspension, motivo)

    def test_no_suspende_sin_motivo(self):
        respuesta = self.client.post(self.url_suspender, {'motivo': ''})
        self.assertEqual(respuesta.status_code, 200)
        self.duenio.refresh_from_db()
        self.assertTrue(self.duenio.activo)

    def test_reactivar_limpia_fecha_y_motivo(self):
        self.suspender_directo()
        respuesta = self.client.post(self.url_reactivar)
        self.assertRedirects(respuesta, self.detalle)
        self.duenio.refresh_from_db()
        self.assertTrue(self.duenio.activo)
        self.assertIsNone(self.duenio.fecha_suspension)
        self.assertEqual(self.duenio.motivo_suspension, '')

    def test_reactivar_por_get_no_esta_permitido(self):
        respuesta = self.client.get(self.url_reactivar)
        self.assertEqual(respuesta.status_code, 405)    

class AltaYEdicionDueniosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = get_user_model().objects.create_user(
            username='staff', password='1234', is_staff=True
        )

    def setUp(self):
        self.client.force_login(self.staff)

    def datos_fisica(self, **extra):
        datos = {
            'nombre': 'Romina',
            'apellido': 'Gaitani',
            'dni': '12345678',
            'cuit_cuil': '20123456786',
            'fecha_nacimiento': '1990-01-01',
            'telefono': '1123456789',
            'email': 'romina@mail.com',
        }
        datos.update(extra)
        return datos

    def test_alta_persona_fisica(self):
        respuesta = self.client.post(reverse('duenios:crear_fisica'), self.datos_fisica())
        self.assertRedirects(respuesta, reverse('duenios:lista'))
        self.assertTrue(PersonaFisica.objects.filter(dni='12345678').exists())

    def test_alta_con_dni_repetido_no_guarda(self):
        self.client.post(reverse('duenios:crear_fisica'), self.datos_fisica())
        respuesta = self.client.post(reverse('duenios:crear_fisica'), self.datos_fisica())
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('dni', respuesta.context['form'].errors)
        self.assertEqual(PersonaFisica.objects.count(), 1)

    def test_alta_con_cuit_incorrecto_no_guarda(self):
        respuesta = self.client.post(
            reverse('duenios:crear_fisica'), self.datos_fisica(cuit_cuil='20123456787')
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('cuit_cuil', respuesta.context['form'].errors)
        self.assertFalse(PersonaFisica.objects.exists())

    def test_alta_persona_juridica(self):
        respuesta = self.client.post(reverse('duenios:crear_juridica'), {
            'nombre': 'Veterinaria Sur SA',
            'cuit_cuil': '30712345671',
            'telefono': '1123456789',
            'email': 'sur@mail.com',
        })
        self.assertRedirects(respuesta, reverse('duenios:lista'))
        self.assertTrue(PersonaJuridica.objects.filter(nombre='Veterinaria Sur SA').exists())

    def test_editar_persona_fisica(self):
        self.client.post(reverse('duenios:crear_fisica'), self.datos_fisica())
        persona = PersonaFisica.objects.get(dni='12345678')
        respuesta = self.client.post(
            reverse('duenios:editar_fisica', args=[persona.pk]),
            self.datos_fisica(nombre='Romina Belen'),
        )
        self.assertRedirects(respuesta, reverse('duenios:lista'))
        persona.refresh_from_db()
        self.assertEqual(persona.nombre, 'Romina Belen')        

    def test_alta_con_cuit_que_no_corresponde_al_dni_no_guarda(self):
        # CUIT válido (verificador correcto) pero con otro DNI adentro
        respuesta = self.client.post(
            reverse('duenios:crear_fisica'),
            self.datos_fisica(dni='11111111', cuit_cuil='20123456786'),
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('cuit_cuil', respuesta.context['form'].errors)
        self.assertFalse(PersonaFisica.objects.exists())        


class AccesoRestringidoDueniosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.comun = get_user_model().objects.create_user(
            username='comun', password='1234'
        )
        cls.duenio = PersonaFisica.objects.create(
            nombre='Romina', apellido='Gaitani', dni='12312312',
            cuit_cuil='27123123127', fecha_nacimiento=date(1990, 1, 1),
            activo=False, fecha_suspension=timezone.now(),
            motivo_suspension=Duenio.MotivoSuspension.BAJA_VOLUNTARIA,
        )

    def assert_rechazado(self, respuesta):
        # Rechazar puede ser mandar al login (302) o dar "prohibido" (403)
        self.assertIn(respuesta.status_code, (302, 403))

    def test_sin_sesion_no_ve_el_listado(self):
        self.assert_rechazado(self.client.get(reverse('duenios:lista')))

    def test_usuario_comun_no_ve_el_listado(self):
        self.client.force_login(self.comun)
        self.assert_rechazado(self.client.get(reverse('duenios:lista')))

    def test_usuario_comun_no_ve_el_detalle(self):
        self.client.force_login(self.comun)
        self.assert_rechazado(
            self.client.get(reverse('duenios:detalle', args=[self.duenio.pk]))
        )

    def test_usuario_comun_no_puede_dar_de_alta(self):
        self.client.force_login(self.comun)
        self.assert_rechazado(self.client.get(reverse('duenios:crear_fisica')))

    def test_usuario_comun_no_puede_reactivar(self):
        self.client.force_login(self.comun)
        respuesta = self.client.post(reverse('duenios:reactivar', args=[self.duenio.pk]))
        self.assert_rechazado(respuesta)
        self.duenio.refresh_from_db()
        self.assertFalse(self.duenio.activo)