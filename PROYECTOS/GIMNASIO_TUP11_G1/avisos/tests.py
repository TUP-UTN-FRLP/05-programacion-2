from datetime import time

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from clases.models import Clase, Dia
from inscripciones.servicios import inscribir_socio
from socios.models import Socio
from .models import Aviso, Notificacion


class AvisosTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user('staff', is_staff=True)
        self.staff.groups.add(Group.objects.get(name='Staff'))
        self.ana = Socio.objects.create(
            nombre='Ana', apellido='Paz', dni='30111222'
        )
        self.ana.clave_cambiada = True
        self.ana.save()
        self.leo = Socio.objects.create(
            nombre='Leo', apellido='Ruiz', dni='30111333'
        )
        self.clase = Clase.objects.create(
            actividad='Yoga', horario=time(9), cupo_maximo=5
        )
        self.clase.dias.add(Dia.objects.get(numero=1))
        inscribir_socio(self.ana, self.clase)

    def enviar(self, **datos):
        self.client.force_login(self.staff)
        return self.client.post(reverse('avisos:crear'), {
            'tipo': 'promocion', 'titulo': '2x1', 'mensaje': 'Hola', **datos
        })

    def test_aviso_llega_a_todos_los_activos(self):
        self.leo.activo = False
        self.leo.save()
        self.enviar()
        self.assertEqual(Notificacion.objects.get().socio, self.ana)

    def test_aviso_solo_a_inscriptos_de_una_clase(self):
        self.enviar(clase=self.clase.pk)
        self.assertEqual(Notificacion.objects.get().socio, self.ana)

    def test_socio_no_puede_enviar_avisos(self):
        self.client.force_login(self.ana.usuario)
        respuesta = self.client.get(reverse('avisos:crear'))
        self.assertEqual(respuesta.status_code, 403)

    def test_campanita_muestra_y_marca_solo_las_propias(self):
        self.enviar()
        self.client.force_login(self.ana.usuario)
        respuesta = self.client.get(reverse('clases_disponibles'))
        self.assertEqual(respuesta.context['sin_leer'], 1)
        self.client.post(reverse('marcar_leidas'))
        self.assertTrue(self.ana.notificaciones.get().leida)
        self.assertFalse(self.leo.notificaciones.get().leida)

    def test_dar_de_baja_a_todos_avisa_a_los_inscriptos(self):
        self.client.force_login(self.staff)
        self.client.post(
            reverse('inscripciones:baja_clase', args=[self.clase.pk]),
            {'motivo': 'Profesor enfermo'},
        )
        self.assertEqual(self.clase.inscripciones.count(), 0)
        self.assertIn('Profesor enfermo', Aviso.objects.get().mensaje)
        self.assertEqual(Notificacion.objects.get().socio, self.ana)

    def test_staff_ve_inscriptos_de_la_clase(self):
        self.client.force_login(self.staff)
        respuesta = self.client.get(
            reverse('clases:inscriptos', args=[self.clase.pk])
        )
        self.assertContains(respuesta, '30111222')
        self.assertNotContains(respuesta, '30111333')

    def test_novedades_informa_el_aviso_recien_enviado(self):
        self.enviar()
        self.client.force_login(self.ana.usuario)
        datos = self.client.get(reverse('novedades')).json()
        self.assertEqual(datos['sin_leer'], 1)
        self.assertEqual(datos['titulo'], '2x1')

    def test_limpiar_vacia_la_campanita_y_conserva_la_estadistica(self):
        self.enviar()
        self.client.force_login(self.ana.usuario)
        self.client.post(reverse('limpiar_notificaciones'))
        datos = self.client.get(reverse('novedades')).json()
        self.assertEqual(datos['sin_leer'], 0)
        self.assertIn('No hay notificaciones', datos['html'])
        self.assertTrue(self.ana.notificaciones.get().leida)
        self.assertFalse(self.leo.notificaciones.get().oculta)

    def test_socio_cancela_solo_su_inscripcion(self):
        self.leo.clave_cambiada = True
        self.leo.save()
        ruta = reverse('cancelar', args=[self.clase.pk])
        self.client.force_login(self.leo.usuario)
        self.assertEqual(self.client.post(ruta).status_code, 404)
        self.client.force_login(self.ana.usuario)
        self.assertContains(self.client.get(ruta), 'Conservar mi lugar')
        self.assertEqual(self.clase.inscripciones.count(), 1)
        self.client.post(ruta)
        self.assertEqual(self.clase.inscripciones.count(), 0)
