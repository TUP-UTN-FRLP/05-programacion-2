"""Pruebas unitarias para la aplicación espacios."""

from decimal import Decimal
from django.core.exceptions import ValidationError
from datetime import time, timedelta
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from peticiones.models import Peticion
from usuarios.models import CustomUser
from .models import EspacioTrabajo


class EspacioTrabajoTestCase(TestCase):
    """Prueba las reglas de validación de los espacios físicos del coworking."""

    def test_catalogo_muestra_imagenes_de_los_espacios(self):
        """Comprueba que cada tipo de espacio tenga una foto en el catálogo público."""
        tipos_espacios = (
            ('BOX-A01', EspacioTrabajo.TipoEspacio.PUESTO_FLEX, 4),
            ('OFI-B02', EspacioTrabajo.TipoEspacio.OFICINA_PRIVADA, 8),
            ('SALA-C01', EspacioTrabajo.TipoEspacio.SALA_REUNIONES, 14),
            ('AUD-D01', EspacioTrabajo.TipoEspacio.AUDITORIO, 60),
        )
        for indice, (codigo, tipo, capacidad) in enumerate(tipos_espacios, start=1):
            EspacioTrabajo.objects.create(
                codigo=codigo,
                nombre=f'Espacio de prueba {indice}',
                tipo=tipo,
                piso=indice,
                capacidad=capacidad,
                tarifa_hora=Decimal('4500.00'),
                equipamiento='Wi-Fi, mesas y sillas ergonómicas',
            )

        respuesta = self.client.get('/')

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, '<img class="espacio-imagen"', count=4, html=False)
        self.assertContains(respuesta, '/static/img/espacios/puesto-flex.jpg')
        self.assertContains(respuesta, '/static/img/espacios/oficina-privada.jpg')
        self.assertContains(respuesta, '/static/img/espacios/sala-reuniones.jpg')

    def test_puesto_flex_con_capacidad_excesiva_falla(self):
        """Comprueba que un puesto flex con más de 4 personas lance ValidationError."""
        espacio = EspacioTrabajo(
            codigo='BOX-A01',
            nombre='Box Individual Norte',
            tipo=EspacioTrabajo.TipoEspacio.PUESTO_FLEX,
            piso=1,
            capacidad=12,
            tarifa_hora=Decimal('2500.00'),
            equipamiento='Monitor 27 pulgadas y silla ergonómica',
        )
        with self.assertRaises(ValidationError):
            espacio.save()


class GestionYDisponibilidadTestCase(TestCase):
    """CRUD de espacios para Staff y grilla de disponibilidad."""

    def setUp(self):
        self.admin = CustomUser.objects.create_user(
            username='admin_sede',
            password='PasswordSegura123!',
            first_name='Lucía',
            last_name='Fernández',
            email='admin@nexowork.com.ar',
            dni='32333444',
            nivel_jerarquia=CustomUser.NivelJerarquia.NIVEL_2_ADMIN,
            legajo_staff='ADM-1001',
            codigo_seguridad_staff='STAFF-2026',
        )
        self.usuario = CustomUser.objects.create_user(
            username='usuario_comun',
            password='PasswordSegura123!',
            first_name='Julián',
            last_name='Pereyra',
            email='julian@correo.com.ar',
            dni='41555666',
        )
        self.espacio = EspacioTrabajo.objects.create(
            codigo='SALA-C01',
            nombre='Sala Catedral',
            tipo=EspacioTrabajo.TipoEspacio.SALA_REUNIONES,
            capacidad=12,
            tarifa_hora=Decimal('5000.00'),
            equipamiento='Pantalla y pizarra',
        )
        self.datos_nuevo = {
            'codigo': 'OFI-B07',
            'nombre': 'Oficina Diagonal',
            'tipo': EspacioTrabajo.TipoEspacio.OFICINA_PRIVADA,
            'piso': 2,
            'capacidad': 6,
            'tarifa_hora': '9000.00',
            'equipamiento': 'Escritorios y aire acondicionado',
            'disponible': 'on',
        }

    def test_usuario_comun_no_accede_a_la_gestion(self):
        self.client.force_login(self.usuario)
        respuesta = self.client.get(reverse('espacios:gestion'))
        self.assertRedirects(respuesta, reverse('usuarios:panel_usuario'), fetch_redirect_response=False)
        self.client.post(reverse('espacios:crear'), self.datos_nuevo)
        self.assertFalse(EspacioTrabajo.objects.filter(codigo='OFI-B07').exists())

    def test_admin_crea_edita_y_deshabilita_un_espacio(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('espacios:crear'), self.datos_nuevo)
        espacio = EspacioTrabajo.objects.get(codigo='OFI-B07')

        self.client.post(
            reverse('espacios:editar', args=[espacio.pk]),
            {**self.datos_nuevo, 'tarifa_hora': '9500.00'},
        )
        espacio.refresh_from_db()
        self.assertEqual(espacio.tarifa_hora, Decimal('9500.00'))

        self.client.post(reverse('espacios:alternar_disponibilidad', args=[espacio.pk]))
        espacio.refresh_from_db()
        self.assertFalse(espacio.disponible)

    def test_formulario_muestra_validaciones_del_modelo(self):
        self.client.force_login(self.admin)
        respuesta = self.client.post(
            reverse('espacios:crear'),
            {**self.datos_nuevo, 'tipo': EspacioTrabajo.TipoEspacio.PUESTO_FLEX, 'codigo': 'BOX-A09'},
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'no puede superar las 4 personas')

    def test_admin_elimina_espacio_sin_historial(self):
        self.client.force_login(self.admin)
        self.client.post(reverse('espacios:eliminar', args=[self.espacio.pk]))
        self.assertFalse(EspacioTrabajo.objects.filter(pk=self.espacio.pk).exists())

    def test_espacio_con_historial_no_se_elimina(self):
        Peticion.objects.create(
            solicitante=self.usuario,
            espacio=self.espacio,
            asunto='Reserva SALA-C01',
            descripcion='Reunión de directorio del estudio.',
            fecha_solicitada=timezone.localdate() + timedelta(days=1),
            hora_inicio=time(10, 0),
            horas=2,
            cantidad_personas=4,
        )
        self.client.force_login(self.admin)
        self.client.post(reverse('espacios:eliminar', args=[self.espacio.pk]))
        self.assertTrue(EspacioTrabajo.objects.filter(pk=self.espacio.pk).exists())

    def test_disponibilidad_marca_franjas_ocupadas_y_pendientes(self):
        manana = timezone.localdate() + timedelta(days=1)
        aceptada = Peticion(
            solicitante=self.usuario,
            espacio=self.espacio,
            asunto='Reserva SALA-C01',
            descripcion='Reunión de directorio del estudio.',
            fecha_solicitada=manana,
            hora_inicio=time(10, 0),
            horas=2,
            cantidad_personas=4,
        )
        aceptada.resolver(self.admin, Peticion.EstadoPeticion.ACEPTADA)
        Peticion.objects.create(
            solicitante=self.usuario,
            espacio=self.espacio,
            asunto='Reserva SALA-C01',
            descripcion='Capacitación interna del equipo.',
            fecha_solicitada=manana,
            hora_inicio=time(15, 0),
            horas=1,
            cantidad_personas=4,
        )
        respuesta = self.client.get(reverse('espacios:disponibilidad'), {'fecha': manana.isoformat()})
        self.assertEqual(respuesta.status_code, 200)
        celdas = {c['inicio']: c['estado'] for c in respuesta.context['filas'][0]['celdas']}
        self.assertEqual(celdas[time(10, 0)], 'ocupado')
        self.assertEqual(celdas[time(11, 0)], 'ocupado')
        self.assertEqual(celdas[time(12, 0)], 'libre')
        self.assertEqual(celdas[time(15, 0)], 'pendiente')

    def test_disponibilidad_ofrece_enlace_de_reserva_al_usuario(self):
        self.client.force_login(self.usuario)
        manana = (timezone.localdate() + timedelta(days=1)).isoformat()
        respuesta = self.client.get(reverse('espacios:disponibilidad'), {'fecha': manana})
        self.assertContains(respuesta, f'?fecha_solicitada={manana}&amp;hora_inicio=09:00')
