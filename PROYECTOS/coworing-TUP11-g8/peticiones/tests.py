"""
Pruebas unitarias integrales de jerarquía de usuarios, permisos y resolución de peticiones.
"""

from datetime import datetime, time, timedelta
from unittest import mock
from decimal import Decimal
from urllib.parse import parse_qs, urlsplit
from django.core import mail
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from base.models import ConfiguracionEmpresa
from espacios.models import EspacioTrabajo
from usuarios.models import CustomUser
from .models import Peticion


class JerarquiaYPeticionesTestCase(TestCase):
    """Verifica el cumplimiento estricto de los 3 niveles de jerarquía y flujo de peticiones."""

    def setUp(self):
        self.superadmin = CustomUser.objects.create_user(
            username='super_utn',
            password='PasswordSegura123!',
            first_name='Martín',
            last_name='Echeverría',
            email='super@miofi.com.ar',
            dni='25111222',
            nivel_jerarquia=CustomUser.NivelJerarquia.NIVEL_3_SUPERADMIN,
        )
        self.admin_nivel2 = CustomUser.objects.create_user(
            username='admin_sede',
            password='PasswordSegura123!',
            first_name='Lucía',
            last_name='Fernández',
            email='admin@miofi.com.ar',
            dni='32333444',
            nivel_jerarquia=CustomUser.NivelJerarquia.NIVEL_2_ADMIN,
            creado_por=self.superadmin,
        )
        self.usuario_comun = CustomUser.objects.create_user(
            username='usuario_comun',
            password='PasswordSegura123!',
            first_name='Julián',
            last_name='Pereyra',
            email='julian@correo.com.ar',
            dni='41555666',
            nivel_jerarquia=CustomUser.NivelJerarquia.NIVEL_1_COMUN,
            creado_por=self.admin_nivel2,
        )
        self.espacio = EspacioTrabajo.objects.create(
            codigo='SALA-C01',
            nombre='Sala de reuniones',
            tipo=EspacioTrabajo.TipoEspacio.SALA_REUNIONES,
            piso=1,
            capacidad=12,
            tarifa_hora=Decimal('5000.00'),
            equipamiento='Pantalla, pizarra y conexión inalámbrica',
        )

    def test_nivel2_no_puede_crear_ni_eliminar_nivel3(self):
        """Comprueba que un Administrador (Nivel 2) no pueda gestionar un Superadministrador (Nivel 3)."""
        self.assertFalse(self.admin_nivel2.puede_gestionar_usuario(self.superadmin))
        self.assertTrue(self.admin_nivel2.puede_gestionar_usuario(self.usuario_comun))

        with self.assertRaises(ValidationError):
            nuevo_super = CustomUser(
                username='intento_ilegal',
                first_name='Pedro',
                last_name='Gómez',
                email='ilegal@miofi.com.ar',
                dni='38999888',
                nivel_jerarquia=CustomUser.NivelJerarquia.NIVEL_3_SUPERADMIN,
                creado_por=self.admin_nivel2,
            )
            nuevo_super.set_password('PasswordSegura123!')
            nuevo_super.save()

    def test_superadmin_puede_gestionar_nivel2_y_nivel1(self):
        """Comprueba que el Superadministrador (Nivel 3) pueda gestionar Nivel 2 y Nivel 1."""
        self.assertTrue(self.superadmin.puede_gestionar_usuario(self.admin_nivel2))
        self.assertTrue(self.superadmin.puede_gestionar_usuario(self.usuario_comun))

    def test_usuario_comun_crea_peticion_y_admin_la_acepta(self):
        """Verifica que Nivel 1 pueda crear una petición y Nivel 2 pueda aceptarla."""
        peticion = Peticion.objects.create(
            solicitante=self.usuario_comun,
            tipo=Peticion.TipoPeticion.CONSULTA_GENERAL,
            asunto='Consulta por planes para un equipo',
            descripcion='Necesitamos saber el costo mensual de un puesto para 6 personas.',
            cantidad_personas=6,
        )
        self.assertEqual(peticion.estado, Peticion.EstadoPeticion.PENDIENTE)

        # Un usuario común NO puede responder consultas
        with self.assertRaises(ValidationError):
            peticion.responder(self.usuario_comun, 'Respuesta no autorizada.')

        # El Administrador Nivel 2 sí puede responderla
        peticion.responder(self.admin_nivel2, 'Le enviamos los planes por correo.')
        peticion.refresh_from_db()
        self.assertEqual(peticion.estado, Peticion.EstadoPeticion.RESPONDIDA)
        self.assertEqual(peticion.evaluado_por, self.admin_nivel2)

    def test_acceso_unificado_no_muestra_enlace_de_administrador(self):
        """El login único no muestra un acceso alternativo según el rol."""
        respuesta = self.client.get(reverse('usuarios:acceso_usuario'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotContains(respuesta, '¿Sos administrador?')

    def test_login_por_email_deriva_a_panel_segun_rol(self):
        """Usuario, Administrador y Superadministrador llegan a su panel."""
        casos = (
            (self.usuario_comun, 'usuarios:panel_usuario'),
            (self.admin_nivel2, 'peticiones:dashboard_admin'),
            (self.superadmin, 'peticiones:dashboard_superadmin'),
        )
        for usuario, ruta in casos:
            respuesta = self.client.post(
                reverse('usuarios:acceso_usuario'),
                {
                    'email': usuario.email,
                    'password': 'PasswordSegura123!',
                },
            )
            self.assertRedirects(
                respuesta,
                reverse(ruta),
                fetch_redirect_response=False,
            )
            self.client.logout()

    def test_login_no_acepta_next_externo(self):
        """Un parámetro next externo no debe desviar el login fuera del sitio."""
        respuesta = self.client.post(
            reverse('usuarios:acceso_usuario'),
            {
                'email': self.usuario_comun.email,
                'password': 'PasswordSegura123!',
                'next': 'https://example.com/',
            },
        )
        self.assertRedirects(
            respuesta,
            reverse('usuarios:panel_usuario'),
            fetch_redirect_response=False,
        )

    def test_superadministrador_ve_su_panel_diferenciado(self):
        """El panel de Superadministrador tiene una ruta y cabecera propias."""
        self.client.force_login(self.superadmin)
        respuesta = self.client.get(reverse('peticiones:dashboard_superadmin'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Panel de Superadministrador')

    def test_navbar_muestra_rol_de_administrador(self):
        """La navegación identifica correctamente al Administrador autenticado."""
        self.client.force_login(self.admin_nivel2)
        respuesta = self.client.get(reverse('peticiones:dashboard_admin'))
        self.assertContains(respuesta, 'admin_sede | Administrador')

    def test_administrador_crea_reserva_confirmada_para_usuario(self):
        """El Administrador puede reservar un espacio a nombre de un usuario común."""
        self.client.force_login(self.admin_nivel2)
        respuesta = self.client.post(
            reverse('peticiones:crear_reserva_administrativa'),
            {
                'solicitante': self.usuario_comun.pk,
                'espacio': self.espacio.pk,
                'fecha_solicitada': (timezone.localdate() + timedelta(days=1)).isoformat(),
                'hora_inicio': '09:30',
                'horas': 2,
                'cantidad_personas': 4,
                'descripcion': 'Reserva solicitada por teléfono.',
            },
        )
        self.assertRedirects(
            respuesta,
            reverse('usuarios:redireccion_post_login'),
            fetch_redirect_response=False,
        )
        reserva = Peticion.objects.get(solicitante=self.usuario_comun)
        self.assertEqual(reserva.estado, Peticion.EstadoPeticion.ACEPTADA)
        self.assertEqual(reserva.evaluado_por, self.admin_nivel2)
        self.assertEqual(reserva.hora_inicio, time(9, 30))
        self.assertEqual(reserva.horas, 2)

    def test_superadministrador_crea_y_da_de_baja_un_administrador(self):
        """El Superadministrador puede crear administradores y retirarles el acceso."""
        self.client.force_login(self.superadmin)
        respuesta_creacion = self.client.post(
            reverse('usuarios:crear_usuario'),
            {
                'username': 'admin_nuevo',
                'first_name': 'Elena',
                'last_name': 'Demo',
                'email': 'elena.admin@miofi.com.ar',
                'dni': '36888777',
                'empresa_o_profesion': 'Operaciones',
                'nivel_jerarquia': CustomUser.NivelJerarquia.NIVEL_2_ADMIN,
                'password1': 'PasswordSegura456!',
                'password2': 'PasswordSegura456!',
            },
        )
        self.assertRedirects(
            respuesta_creacion,
            reverse('peticiones:dashboard_superadmin'),
            fetch_redirect_response=False,
        )
        administrador = CustomUser.objects.get(username='admin_nuevo')
        self.assertTrue(administrador.is_staff)
        self.assertFalse(administrador.is_superuser)

        respuesta_baja = self.client.post(
            reverse('usuarios:eliminar_usuario', args=[administrador.pk]),
        )
        self.assertRedirects(
            respuesta_baja,
            reverse('peticiones:dashboard_superadmin'),
            fetch_redirect_response=False,
        )
        administrador.refresh_from_db()
        self.assertFalse(administrador.is_active)

    def test_catalogo_lleva_a_la_busqueda_por_fecha_y_personas(self):
        """Regla 6: el catálogo no salta directo al espacio; primero se piden fecha y personas."""
        respuesta = self.client.get(reverse('base:landing'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, reverse('peticiones:buscar_espacios'))
        self.assertNotContains(
            respuesta,
            reverse('peticiones:solicitar_reserva', args=[self.espacio.pk]),
        )

    def test_reserva_sin_sesion_exige_login_y_preserva_destino(self):
        """Una persona sin sesión debe iniciar sesión antes de solicitar el alquiler."""
        destino = reverse('peticiones:solicitar_reserva', args=[self.espacio.pk])
        respuesta = self.client.get(destino)
        self.assertEqual(respuesta.status_code, 302)
        ubicacion = urlsplit(respuesta['Location'])
        self.assertEqual(ubicacion.path, reverse('usuarios:acceso_usuario'))
        self.assertEqual(parse_qs(ubicacion.query)['next'], [destino])

        respuesta_login = self.client.post(
            reverse('usuarios:acceso_usuario'),
            {
                'email': self.usuario_comun.email,
                'password': 'PasswordSegura123!',
                'next': destino,
            },
        )
        self.assertRedirects(
            respuesta_login,
            destino,
            fetch_redirect_response=False,
        )

    def test_usuario_autenticado_puede_enviar_solicitud_de_alquiler(self):
        """La solicitud queda vinculada al usuario, al espacio y a la aprobación administrativa."""
        self.client.force_login(self.usuario_comun)
        respuesta = self.client.post(
            reverse('peticiones:solicitar_reserva', args=[self.espacio.pk]),
            {
                'fecha_solicitada': (timezone.localdate() + timedelta(days=1)).isoformat(),
                'hora_inicio': '10:00',
                'horas': 2,
                'cantidad_personas': 4,
                'descripcion': 'Reunión de planificación del equipo.',
            },
        )
        self.assertRedirects(
            respuesta,
            reverse('usuarios:panel_usuario'),
            fetch_redirect_response=False,
        )
        peticion = Peticion.objects.get(solicitante=self.usuario_comun)
        self.assertEqual(peticion.espacio, self.espacio)
        self.assertEqual(peticion.estado, Peticion.EstadoPeticion.PENDIENTE)
        self.assertEqual(peticion.hora_inicio, time(10, 0))
        self.assertEqual(peticion.horas, 2)
        self.assertEqual(peticion.precio_estimado, Decimal('10000.00'))

    def test_solicitud_de_alquiler_rechaza_cantidad_mayor_a_capacidad(self):
        """La solicitud no puede exceder la capacidad del espacio."""
        self.client.force_login(self.usuario_comun)
        respuesta = self.client.post(
            reverse('peticiones:solicitar_reserva', args=[self.espacio.pk]),
            {
                'fecha_solicitada': (timezone.localdate() + timedelta(days=1)).isoformat(),
                'hora_inicio': '10:00',
                'horas': 2,
                'cantidad_personas': self.espacio.capacidad + 1,
                'descripcion': 'Reunión de planificación del equipo.',
            },
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'admite hasta 12 personas')
        self.assertFalse(Peticion.objects.exists())


class ReservasYHorariosTestCase(TestCase):
    """Reglas de horario, superposición, resolución única y cancelación de reservas."""

    def setUp(self):
        # Reutiliza los usuarios y el espacio de la suite de jerarquía sin heredar sus tests
        JerarquiaYPeticionesTestCase.setUp(self)
        self.manana = timezone.localdate() + timedelta(days=1)
        self.otro_usuario = CustomUser.objects.create_user(
            username='otra_usuaria',
            password='PasswordSegura123!',
            first_name='Carla',
            last_name='Suárez',
            email='carla@correo.com.ar',
            dni='40111222',
        )

    def _reserva(self, hora, horas, solicitante=None, estado_aceptada=False, **extra):
        peticion = Peticion(
            solicitante=solicitante or self.usuario_comun,
            espacio=self.espacio,
            tipo=Peticion.TipoPeticion.RESERVA_ESPACIO,
            asunto=f'Reserva {self.espacio.codigo}',
            descripcion='Reunión de trabajo del equipo comercial.',
            fecha_solicitada=extra.pop('fecha', self.manana),
            hora_inicio=hora,
            horas=horas,
            cantidad_personas=4,
            **extra,
        )
        if estado_aceptada:
            peticion.resolver(self.admin_nivel2, Peticion.EstadoPeticion.ACEPTADA)
        else:
            peticion.save()
        return peticion

    # --- Resolución única ---------------------------------------------------

    def test_peticion_resuelta_no_puede_volver_a_resolverse(self):
        peticion = self._reserva(time(10, 0), 2)
        peticion.resolver(self.admin_nivel2, Peticion.EstadoPeticion.ACEPTADA)
        with self.assertRaises(ValidationError):
            peticion.resolver(self.admin_nivel2, Peticion.EstadoPeticion.DENEGADA)
        peticion.refresh_from_db()
        self.assertEqual(peticion.estado, Peticion.EstadoPeticion.ACEPTADA)

    def test_reenviar_post_de_resolucion_no_cambia_el_estado(self):
        peticion = self._reserva(time(10, 0), 2)
        self.client.force_login(self.admin_nivel2)
        url = reverse('peticiones:procesar_peticion', args=[peticion.pk])
        self.client.post(url, {'decision': 'ACEPTADA'})
        self.client.post(url, {'decision': 'DENEGADA'})
        peticion.refresh_from_db()
        self.assertEqual(peticion.estado, Peticion.EstadoPeticion.ACEPTADA)

    # --- Horario y superposición -------------------------------------------

    def test_reserva_de_espacio_exige_horario(self):
        with self.assertRaises(ValidationError):
            self._reserva(None, None)

    def test_no_se_puede_solicitar_franja_ya_reservada(self):
        self._reserva(time(10, 0), 2, estado_aceptada=True)
        with self.assertRaises(ValidationError):
            self._reserva(time(11, 0), 2, solicitante=self.otro_usuario)

    def test_franja_contigua_si_esta_permitida(self):
        self._reserva(time(10, 0), 2, estado_aceptada=True)
        contigua = self._reserva(time(12, 0), 2, solicitante=self.otro_usuario)
        self.assertEqual(contigua.estado, Peticion.EstadoPeticion.PENDIENTE)

    def test_otro_dia_u_otro_espacio_no_se_superponen(self):
        self._reserva(time(10, 0), 2, estado_aceptada=True)
        otro_dia = self._reserva(
            time(10, 0), 2, solicitante=self.otro_usuario, fecha=self.manana + timedelta(days=1)
        )
        self.assertIsNotNone(otro_dia.pk)

    def test_no_se_aceptan_dos_pendientes_superpuestas(self):
        primera = self._reserva(time(10, 0), 2)
        segunda = self._reserva(time(11, 0), 2, solicitante=self.otro_usuario)
        primera.resolver(self.admin_nivel2, Peticion.EstadoPeticion.ACEPTADA)
        self.assertTrue(segunda.reservas_superpuestas())
        with self.assertRaises(ValidationError):
            segunda.resolver(self.admin_nivel2, Peticion.EstadoPeticion.ACEPTADA)
        segunda.refresh_from_db()
        self.assertEqual(segunda.estado, Peticion.EstadoPeticion.PENDIENTE)
        # Denegarla sí es posible
        segunda.resolver(self.admin_nivel2, Peticion.EstadoPeticion.DENEGADA)
        self.assertEqual(segunda.estado, Peticion.EstadoPeticion.DENEGADA)

    def test_reserva_en_fecha_pasada_es_rechazada(self):
        with self.assertRaises(ValidationError):
            self._reserva(time(10, 0), 2, fecha=timezone.localdate() - timedelta(days=1))

    def test_reserva_fuera_del_horario_de_atencion_es_rechazada(self):
        from base.models import ConfiguracionEmpresa
        ConfiguracionEmpresa.objects.create(
            nombre_comercial='MiOfi',
            razon_social='MiOfi Espacios S.A.',
            cuit='30-71549821-9',
            eslogan_bienvenida='Bienvenidos al coworking de prueba.',
            descripcion_institucional='Descripción institucional de prueba con más de cuarenta caracteres.',
            direccion_sede='Av. 7 N° 842, La Plata',
            telefono_contacto='+54 221 425-8900',
            email_institucional='admin@miofi.com.ar',
            hora_apertura=time(8, 0),
            hora_cierre=time(20, 0),
        )
        with self.assertRaises(ValidationError):
            self._reserva(time(19, 0), 2)
        with self.assertRaises(ValidationError):
            self._reserva(time(7, 0), 2)
        self.assertIsNotNone(self._reserva(time(18, 0), 2).pk)

    def test_formulario_muestra_error_de_superposicion(self):
        self._reserva(time(10, 0), 2, solicitante=self.otro_usuario, estado_aceptada=True)
        self.client.force_login(self.usuario_comun)
        respuesta = self.client.post(
            reverse('peticiones:solicitar_reserva', args=[self.espacio.pk]),
            {
                'fecha_solicitada': self.manana.isoformat(),
                'hora_inicio': '11:00',
                'horas': 1,
                'cantidad_personas': 2,
                'descripcion': 'Reunión breve con un cliente.',
            },
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'ya está reservado')
        self.assertEqual(Peticion.objects.filter(solicitante=self.usuario_comun).count(), 0)

    def test_reserva_administrativa_superpuesta_muestra_error(self):
        self._reserva(time(10, 0), 2, estado_aceptada=True)
        self.client.force_login(self.admin_nivel2)
        self.client.post(
            reverse('peticiones:crear_reserva_administrativa'),
            {
                'solicitante': self.otro_usuario.pk,
                'espacio': self.espacio.pk,
                'fecha_solicitada': self.manana.isoformat(),
                'hora_inicio': '10:30',
                'horas': 1,
                'cantidad_personas': 2,
                'descripcion': 'Reserva tomada por teléfono.',
            },
        )
        self.assertFalse(Peticion.objects.filter(solicitante=self.otro_usuario).exists())

    def test_precio_estimado(self):
        reserva = self._reserva(time(10, 0), 3)
        self.assertEqual(reserva.precio_estimado, Decimal('15000.00'))

    # --- Cancelación ----------------------------------------------------------

    def test_usuario_cancela_su_peticion_pendiente(self):
        peticion = self._reserva(time(10, 0), 2)
        self.client.force_login(self.usuario_comun)
        self.client.post(reverse('peticiones:cancelar_peticion', args=[peticion.pk]))
        peticion.refresh_from_db()
        self.assertEqual(peticion.estado, Peticion.EstadoPeticion.CANCELADA)

    def test_cancelar_libera_la_franja(self):
        peticion = self._reserva(time(10, 0), 2)
        peticion.cancelar(self.usuario_comun)
        nueva = self._reserva(time(10, 0), 2, solicitante=self.otro_usuario, estado_aceptada=True)
        self.assertEqual(nueva.estado, Peticion.EstadoPeticion.ACEPTADA)

    def test_no_se_puede_cancelar_peticion_ajena(self):
        peticion = self._reserva(time(10, 0), 2)
        self.client.force_login(self.otro_usuario)
        respuesta = self.client.post(reverse('peticiones:cancelar_peticion', args=[peticion.pk]))
        self.assertEqual(respuesta.status_code, 404)
        peticion.refresh_from_db()
        self.assertEqual(peticion.estado, Peticion.EstadoPeticion.PENDIENTE)

    def test_no_se_puede_cancelar_peticion_resuelta(self):
        peticion = self._reserva(time(10, 0), 2, estado_aceptada=True)
        with self.assertRaises(ValidationError):
            peticion.cancelar(self.usuario_comun)

    # --- Dashboard: filtros y paginación -------------------------------------

    def test_dashboard_filtra_registro_por_estado(self):
        self._reserva(time(9, 0), 1, estado_aceptada=True)
        pendiente = self._reserva(time(14, 0), 1)
        self.client.force_login(self.admin_nivel2)
        respuesta = self.client.get(reverse('peticiones:dashboard_admin'), {'estado': 'ACEPTADA'})
        registro = list(respuesta.context['pagina_registro'])
        self.assertEqual(len(registro), 1)
        self.assertEqual(registro[0].estado, Peticion.EstadoPeticion.ACEPTADA)
        self.assertNotIn(pendiente, registro)

    def test_dashboard_pagina_el_registro(self):
        for hora in range(8, 20):
            self._reserva(time(hora, 0), 1)
        self.client.force_login(self.admin_nivel2)
        respuesta = self.client.get(reverse('peticiones:dashboard_admin'))
        self.assertEqual(len(respuesta.context['pagina_registro']), 10)
        respuesta = self.client.get(reverse('peticiones:dashboard_admin'), {'pagina': 2})
        self.assertEqual(len(respuesta.context['pagina_registro']), 2)

    def test_dashboard_busca_usuarios(self):
        self.client.force_login(self.admin_nivel2)
        respuesta = self.client.get(reverse('peticiones:dashboard_admin'), {'q_usuario': 'Suárez'})
        usuarios = [item['instancia'] for item in respuesta.context['usuarios_con_permiso']]
        self.assertEqual(usuarios, [self.otro_usuario])


class ReservasVencidasYCorreoTestCase(TestCase):
    """Reservas cuyo horario ya pasó y correo de confirmación al aceptar."""

    def setUp(self):
        ReservasYHorariosTestCase.setUp(self)

    _reserva = ReservasYHorariosTestCase._reserva

    def _vencer(self, peticion, dias=3):
        # Simula una solicitud que quedó pendiente hasta después de su fecha
        Peticion.objects.filter(pk=peticion.pk).update(
            fecha_solicitada=timezone.localdate() - timedelta(days=dias)
        )
        peticion.refresh_from_db()
        return peticion

    def test_reserva_vencida_no_puede_aceptarse(self):
        peticion = self._vencer(self._reserva(time(10, 0), 2))
        self.assertTrue(peticion.esta_vencida)
        with self.assertRaises(ValidationError):
            peticion.resolver(self.admin_nivel2, Peticion.EstadoPeticion.ACEPTADA)
        peticion.refresh_from_db()
        self.assertEqual(peticion.estado, Peticion.EstadoPeticion.PENDIENTE)

    def test_reserva_vencida_si_puede_denegarse(self):
        peticion = self._vencer(self._reserva(time(10, 0), 2))
        peticion.resolver(self.admin_nivel2, Peticion.EstadoPeticion.DENEGADA)
        self.assertEqual(peticion.estado, Peticion.EstadoPeticion.DENEGADA)

    def test_reserva_futura_no_esta_vencida(self):
        self.assertFalse(self._reserva(time(10, 0), 2).esta_vencida)

    def test_dashboard_marca_la_reserva_vencida(self):
        self._vencer(self._reserva(time(10, 0), 2))
        self.client.force_login(self.admin_nivel2)
        respuesta = self.client.get(reverse('peticiones:dashboard_admin'))
        self.assertContains(respuesta, 'Vencida: el horario ya pasó')

    def test_aceptar_reserva_envia_correo_al_solicitante(self):
        peticion = self._reserva(time(10, 0), 2)
        self.client.force_login(self.admin_nivel2)
        self.client.post(
            reverse('peticiones:procesar_peticion', args=[peticion.pk]),
            {'decision': 'ACEPTADA', 'observacion_resolucion': 'Traer DNI.'},
        )
        self.assertEqual(len(mail.outbox), 1)
        correo = mail.outbox[0]
        self.assertEqual(correo.to, [self.usuario_comun.email])
        self.assertIn('Reserva confirmada', correo.subject)
        self.assertIn(self.espacio.codigo, correo.body)
        self.assertIn('10:00 a 12:00', correo.body)
        self.assertIn('Traer DNI.', correo.body)

    def test_denegar_reserva_no_envia_correo(self):
        peticion = self._reserva(time(10, 0), 2)
        self.client.force_login(self.admin_nivel2)
        self.client.post(
            reverse('peticiones:procesar_peticion', args=[peticion.pk]),
            {'decision': 'DENEGADA'},
        )
        self.assertEqual(len(mail.outbox), 0)

    def test_reserva_administrativa_envia_correo(self):
        self.client.force_login(self.admin_nivel2)
        self.client.post(reverse('peticiones:crear_reserva_administrativa'), {
            'solicitante': self.usuario_comun.pk,
            'espacio': self.espacio.pk,
            'fecha_solicitada': self.manana.isoformat(),
            'hora_inicio': '15:00',
            'horas': 1,
            'cantidad_personas': 2,
            'descripcion': 'Reserva cargada desde administración.',
        })
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.usuario_comun.email])

    def test_falla_del_correo_no_revierte_la_aceptacion(self):
        peticion = self._reserva(time(10, 0), 2)
        self.client.force_login(self.admin_nivel2)
        with mock.patch('peticiones.notificaciones.send_mail', side_effect=OSError('SMTP caído')):
            respuesta = self.client.post(
                reverse('peticiones:procesar_peticion', args=[peticion.pk]),
                {'decision': 'ACEPTADA'},
                follow=True,
            )
        peticion.refresh_from_db()
        self.assertEqual(peticion.estado, Peticion.EstadoPeticion.ACEPTADA)
        self.assertContains(respuesta, 'no se pudo enviar el correo')


class EdicionDeReservasTestCase(TestCase):
    """El Usuario puede modificar sus reservas mientras sigan pendientes."""

    def setUp(self):
        ReservasYHorariosTestCase.setUp(self)

    _reserva = ReservasYHorariosTestCase._reserva

    def _datos(self, **cambios):
        datos = {
            'fecha_solicitada': (self.manana + timedelta(days=1)).isoformat(),
            'hora_inicio': '15:00',
            'horas': 3,
            'cantidad_personas': 2,
            'descripcion': 'Cambio de horario por agenda del equipo.',
        }
        datos.update(cambios)
        return datos

    def _url(self, peticion):
        return reverse('peticiones:editar_reserva', args=[peticion.pk])

    # --- Método de dominio ----------------------------------------------------

    def test_solicitante_modifica_su_reserva_pendiente(self):
        peticion = self._reserva(time(10, 0), 2)
        peticion.editar(self.usuario_comun, hora_inicio=time(14, 0), horas=1, cantidad_personas=3)
        peticion.refresh_from_db()
        self.assertEqual(peticion.hora_inicio, time(14, 0))
        self.assertEqual(peticion.horas, 1)
        self.assertEqual(peticion.cantidad_personas, 3)
        self.assertEqual(peticion.estado, Peticion.EstadoPeticion.PENDIENTE)

    def test_otro_usuario_no_puede_modificarla(self):
        peticion = self._reserva(time(10, 0), 2)
        with self.assertRaises(ValidationError):
            peticion.editar(self.otro_usuario, horas=1)

    def test_reserva_aceptada_no_puede_modificarse(self):
        peticion = self._reserva(time(10, 0), 2, estado_aceptada=True)
        with self.assertRaises(ValidationError):
            peticion.editar(self.usuario_comun, horas=1)

    def test_no_se_puede_cambiar_el_espacio_ni_el_estado(self):
        peticion = self._reserva(time(10, 0), 2)
        with self.assertRaises(ValidationError):
            peticion.editar(self.usuario_comun, estado=Peticion.EstadoPeticion.ACEPTADA)

    def test_no_puede_moverse_a_un_horario_pasado(self):
        peticion = self._reserva(time(10, 0), 2)
        with self.assertRaises(ValidationError):
            peticion.editar(
                self.usuario_comun, fecha_solicitada=timezone.localdate() - timedelta(days=1)
            )
        self.assertEqual(peticion.fecha_solicitada, self.manana)

    def test_no_puede_moverse_sobre_una_reserva_aceptada(self):
        self._reserva(time(14, 0), 2, solicitante=self.otro_usuario, estado_aceptada=True)
        peticion = self._reserva(time(10, 0), 2)
        with self.assertRaises(ValidationError):
            peticion.editar(self.usuario_comun, hora_inicio=time(15, 0))
        peticion.refresh_from_db()
        self.assertEqual(peticion.hora_inicio, time(10, 0))

    def test_reserva_vencida_puede_reprogramarse(self):
        peticion = self._reserva(time(10, 0), 2)
        Peticion.objects.filter(pk=peticion.pk).update(
            fecha_solicitada=timezone.localdate() - timedelta(days=2)
        )
        peticion.refresh_from_db()
        peticion.editar(self.usuario_comun, fecha_solicitada=self.manana)
        self.assertFalse(peticion.esta_vencida)

    # --- Vista ----------------------------------------------------------------

    def test_formulario_se_precarga_con_la_reserva(self):
        peticion = self._reserva(time(10, 0), 2)
        self.client.force_login(self.usuario_comun)
        respuesta = self.client.get(self._url(peticion))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, f'Modificar reserva #{peticion.pk}')
        self.assertEqual(respuesta.context['form'].initial['hora_inicio'], time(10, 0))

    def test_post_guarda_los_cambios(self):
        peticion = self._reserva(time(10, 0), 2)
        self.client.force_login(self.usuario_comun)
        respuesta = self.client.post(self._url(peticion), self._datos())
        self.assertRedirects(respuesta, reverse('usuarios:panel_usuario'))
        peticion.refresh_from_db()
        self.assertEqual(peticion.hora_inicio, time(15, 0))
        self.assertEqual(peticion.horas, 3)
        self.assertEqual(peticion.fecha_solicitada, self.manana + timedelta(days=1))

    def test_post_superpuesto_muestra_error_y_no_guarda(self):
        self._reserva(time(15, 0), 2, solicitante=self.otro_usuario, estado_aceptada=True)
        peticion = self._reserva(time(10, 0), 2)
        self.client.force_login(self.usuario_comun)
        respuesta = self.client.post(
            self._url(peticion),
            self._datos(fecha_solicitada=self.manana.isoformat(), hora_inicio='16:00', horas=1),
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'ya está reservado')
        peticion.refresh_from_db()
        self.assertEqual(peticion.hora_inicio, time(10, 0))

    def test_no_puede_editar_reserva_ajena_por_url(self):
        peticion = self._reserva(time(10, 0), 2)
        self.client.force_login(self.otro_usuario)
        self.assertEqual(self.client.get(self._url(peticion)).status_code, 404)

    def test_reserva_aceptada_redirige_al_panel(self):
        peticion = self._reserva(time(10, 0), 2, estado_aceptada=True)
        self.client.force_login(self.usuario_comun)
        respuesta = self.client.get(self._url(peticion))
        self.assertRedirects(respuesta, reverse('usuarios:panel_usuario'))

    def test_panel_muestra_boton_modificar_solo_en_pendientes(self):
        pendiente = self._reserva(time(10, 0), 2)
        aceptada = self._reserva(time(15, 0), 1, estado_aceptada=True)
        self.client.force_login(self.usuario_comun)
        respuesta = self.client.get(reverse('usuarios:panel_usuario'))
        self.assertContains(respuesta, self._url(pendiente))
        self.assertNotContains(respuesta, self._url(aceptada))


class ReservasYConsultasTestCase(TestCase):
    """Regla 6: sin categorías. Solo hay reservas de espacio y consultas."""

    def setUp(self):
        ReservasYHorariosTestCase.setUp(self)

    _reserva = ReservasYHorariosTestCase._reserva

    def test_solo_existen_reserva_y_consulta(self):
        self.assertEqual(
            set(Peticion.TipoPeticion.values),
            {Peticion.TipoPeticion.RESERVA_ESPACIO, Peticion.TipoPeticion.CONSULTA_GENERAL},
        )

    def test_reserva_sin_espacio_es_invalida(self):
        with self.assertRaises(ValidationError):
            Peticion.objects.create(
                solicitante=self.usuario_comun,
                tipo=Peticion.TipoPeticion.RESERVA_ESPACIO,
                asunto='Reserva sin espacio',
                descripcion='Una reserva tiene que indicar qué espacio ocupa.',
            )

    def test_consulta_no_puede_llevar_horario(self):
        with self.assertRaises(ValidationError):
            Peticion.objects.create(
                solicitante=self.usuario_comun,
                tipo=Peticion.TipoPeticion.CONSULTA_GENERAL,
                asunto='Consulta con horario',
                descripcion='Una consulta no ocupa ningún espacio en ningún horario.',
                fecha_solicitada=self.manana,
                hora_inicio=time(10, 0),
                horas=1,
            )

    def test_panel_crea_una_consulta(self):
        self.client.force_login(self.usuario_comun)
        respuesta = self.client.post(reverse('usuarios:panel_usuario'), {
            'asunto': 'Planes mensuales',
            'descripcion': 'Quisiera conocer los planes mensuales para dos personas.',
        })
        self.assertRedirects(respuesta, reverse('usuarios:panel_usuario'))
        consulta = Peticion.objects.get(solicitante=self.usuario_comun)
        self.assertEqual(consulta.tipo, Peticion.TipoPeticion.CONSULTA_GENERAL)
        self.assertIsNone(consulta.espacio)
        self.assertIsNone(consulta.hora_inicio)
        self.assertEqual(consulta.estado, Peticion.EstadoPeticion.PENDIENTE)

    def test_panel_ignora_campos_de_reserva_enviados_a_mano(self):
        self.client.force_login(self.usuario_comun)
        self.client.post(reverse('usuarios:panel_usuario'), {
            'tipo': Peticion.TipoPeticion.RESERVA_ESPACIO,
            'espacio': self.espacio.pk,
            'hora_inicio': '10:00',
            'horas': 2,
            'asunto': 'Intento de reservar por el panel',
            'descripcion': 'Esto no debe crear una reserva, solo una consulta.',
        })
        consulta = Peticion.objects.get(solicitante=self.usuario_comun)
        self.assertEqual(consulta.tipo, Peticion.TipoPeticion.CONSULTA_GENERAL)
        self.assertIsNone(consulta.espacio)
        self.assertIsNone(consulta.horas)

    def test_panel_no_muestra_categorias(self):
        self.client.force_login(self.usuario_comun)
        respuesta = self.client.get(reverse('usuarios:panel_usuario'))
        self.assertContains(respuesta, 'Nueva consulta')
        self.assertNotContains(respuesta, 'name="tipo"')
        self.assertNotContains(respuesta, 'Membresía')
        self.assertContains(respuesta, reverse('espacios:disponibilidad'))

    def test_consulta_no_se_puede_modificar_como_reserva(self):
        consulta = Peticion.objects.create(
            solicitante=self.usuario_comun,
            tipo=Peticion.TipoPeticion.CONSULTA_GENERAL,
            asunto='Consulta cualquiera',
            descripcion='Detalle suficiente de la consulta enviada.',
        )
        self.assertFalse(consulta.puede_editarse)


class BusquedaDeEspaciosTestCase(TestCase):
    """Regla 6: primero fecha, horario y personas; después solo los espacios que sirven."""

    def setUp(self):
        ReservasYHorariosTestCase.setUp(self)
        # self.espacio: SALA-C01, capacidad 12
        self.puesto = EspacioTrabajo.objects.create(
            codigo='BOX-A01', nombre='Puesto flex', tipo=EspacioTrabajo.TipoEspacio.PUESTO_FLEX,
            capacidad=2, tarifa_hora=Decimal('1000.00'), equipamiento='Escritorio y enchufe',
        )
        self.deshabilitado = EspacioTrabajo.objects.create(
            codigo='OFI-B01', nombre='Oficina cerrada', tipo=EspacioTrabajo.TipoEspacio.OFICINA_PRIVADA,
            capacidad=20, equipamiento='Mobiliario completo', disponible=False,
        )

    _reserva = ReservasYHorariosTestCase._reserva

    def _codigos(self, resultados):
        return [r['espacio'].codigo for r in resultados]

    def _buscar(self, **cambios):
        datos = {
            'fecha_solicitada': self.manana.isoformat(),
            'hora_inicio': '10:00',
            'horas': 2,
            'cantidad_personas': 2,
        }
        datos.update(cambios)
        return self.client.get(reverse('peticiones:buscar_espacios'), datos)

    # --- Lógica del modelo ----------------------------------------------------

    def test_filtra_por_capacidad_y_espacios_habilitados(self):
        resultados = Peticion.buscar_espacios_libres(self.manana, time(10, 0), 2, 2)
        self.assertEqual(self._codigos(resultados), ['BOX-A01', 'SALA-C01'])
        resultados = Peticion.buscar_espacios_libres(self.manana, time(10, 0), 2, 5)
        self.assertEqual(self._codigos(resultados), ['SALA-C01'])

    def test_excluye_espacios_con_reserva_aceptada_superpuesta(self):
        self._reserva(time(11, 0), 1, estado_aceptada=True)
        resultados = Peticion.buscar_espacios_libres(self.manana, time(10, 0), 2, 2)
        self.assertEqual(self._codigos(resultados), ['BOX-A01'])

    def test_franja_contigua_sigue_disponible(self):
        self._reserva(time(12, 0), 2, estado_aceptada=True)
        resultados = Peticion.buscar_espacios_libres(self.manana, time(10, 0), 2, 2)
        self.assertIn('SALA-C01', self._codigos(resultados))

    def test_pendientes_no_bloquean_pero_se_informan(self):
        self._reserva(time(10, 0), 1)
        resultados = {r['espacio'].codigo: r for r in Peticion.buscar_espacios_libres(self.manana, time(10, 0), 2, 2)}
        self.assertEqual(resultados['SALA-C01']['pendientes'], 1)
        self.assertEqual(resultados['BOX-A01']['pendientes'], 0)

    def test_calcula_precio_estimado(self):
        resultados = {r['espacio'].codigo: r for r in Peticion.buscar_espacios_libres(self.manana, time(10, 0), 3, 1)}
        self.assertEqual(resultados['SALA-C01']['precio_estimado'], Decimal('15000.00'))
        self.assertEqual(resultados['BOX-A01']['precio_estimado'], Decimal('3000.00'))

    # --- Vista ----------------------------------------------------------------

    def test_sin_datos_muestra_solo_el_formulario(self):
        respuesta = self.client.get(reverse('peticiones:buscar_espacios'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertIsNone(respuesta.context['resultados'])
        self.assertNotContains(respuesta, 'Espacios disponibles')

    def test_visitante_puede_buscar(self):
        respuesta = self._buscar(cantidad_personas=5)
        self.assertEqual(self._codigos(respuesta.context['resultados']), ['SALA-C01'])
        self.assertContains(respuesta, 'Reservar este espacio')

    def test_boton_reservar_precarga_la_solicitud(self):
        self.client.force_login(self.usuario_comun)
        respuesta = self._buscar(hora_inicio='15:00', horas=3, cantidad_personas=4)
        url = reverse('peticiones:solicitar_reserva', args=[self.espacio.pk])
        self.assertContains(respuesta, url)
        enlace = f'{url}?{respuesta.context["parametros_reserva"]}'
        inicial = self.client.get(enlace).context['form'].initial
        self.assertEqual(inicial['fecha_solicitada'], self.manana.isoformat())
        self.assertEqual(inicial['hora_inicio'], '15:00')
        self.assertEqual(inicial['horas'], '3')
        self.assertEqual(inicial['cantidad_personas'], '4')

    def test_administrador_ve_resultados_sin_boton_reservar(self):
        self.client.force_login(self.admin_nivel2)
        respuesta = self._buscar()
        self.assertTrue(respuesta.context['resultados'])
        self.assertNotContains(respuesta, 'Reservar este espacio')

    def test_rechaza_fecha_pasada(self):
        respuesta = self._buscar(fecha_solicitada=(timezone.localdate() - timedelta(days=1)).isoformat())
        self.assertIsNone(respuesta.context['resultados'])
        self.assertContains(respuesta, 'no puede ser anterior a hoy')

    def _a_las_15_de_hoy(self):
        """Simula que son las 15:00 de hoy (sin afectar otras conversiones de hora)."""
        real = timezone.localtime
        ahora = timezone.make_aware(datetime.combine(timezone.localdate(), time(15, 0)))
        return mock.patch(
            'django.utils.timezone.localtime',
            side_effect=lambda valor=None, *a, **k: ahora if valor is None else real(valor, *a, **k),
        )

    def test_rechaza_hora_que_ya_paso_hoy(self):
        with self._a_las_15_de_hoy():
            respuesta = self._buscar(fecha_solicitada=timezone.localdate().isoformat(), hora_inicio='09:00')
        self.assertIsNone(respuesta.context['resultados'])
        self.assertContains(respuesta, 'ya pasó para el día de hoy')

    def test_acepta_hora_futura_de_hoy(self):
        with self._a_las_15_de_hoy():
            respuesta = self._buscar(fecha_solicitada=timezone.localdate().isoformat(), hora_inicio='16:00')
        self.assertTrue(respuesta.context['resultados'])

    def test_formulario_de_reserva_rechaza_hora_que_ya_paso_hoy(self):
        from .forms import ReservaEspacioForm
        datos = {
            'fecha_solicitada': timezone.localdate().isoformat(), 'hora_inicio': '09:00',
            'horas': 1, 'cantidad_personas': 1, 'descripcion': 'Reunión breve de equipo contable',
        }
        with self._a_las_15_de_hoy():
            form = ReservaEspacioForm(datos, espacio=self.espacio)
            self.assertFalse(form.is_valid())
        self.assertIn('hora_inicio', form.errors)

    def test_precios_con_separador_de_miles(self):
        from .notificaciones import formatear_precio
        self.assertEqual(formatear_precio(Decimal('28000')), '28.000,00')
        respuesta = self._buscar(horas=3, cantidad_personas=1)
        self.assertContains(respuesta, '$15.000,00')

    def test_rechaza_horario_fuera_de_atencion(self):
        ConfiguracionEmpresa.objects.create(
            nombre_comercial='MiOfi La Plata', razon_social='MiOfi Espacios S.A.',
            cuit='30-71234567-9', eslogan_bienvenida='Bienvenido a tu espacio profesional',
            descripcion_institucional='Empresa de gestión de espacios de trabajo colaborativo en La Plata.',
            direccion_sede='Av. 7 N° 842, La Plata', telefono_contacto='+54 221 425-8900',
            email_institucional='contacto@miofi.com.ar',
            hora_apertura=time(8, 0), hora_cierre=time(20, 0),
        )
        respuesta = self._buscar(hora_inicio='19:00', horas=2)
        self.assertIsNone(respuesta.context['resultados'])
        self.assertContains(respuesta, 'horario de atención')

    def test_sin_resultados_muestra_mensaje(self):
        respuesta = self._buscar(cantidad_personas=50)
        self.assertEqual(respuesta.context['resultados'], [])
        self.assertContains(respuesta, 'No hay espacios libres')


class BandejaDeConsultasTestCase(TestCase):
    """Las consultas se responden con texto y el usuario ve la respuesta."""

    def setUp(self):
        ReservasYHorariosTestCase.setUp(self)
        self.consulta = Peticion.objects.create(
            solicitante=self.usuario_comun,
            tipo=Peticion.TipoPeticion.CONSULTA_GENERAL,
            asunto='Planes mensuales',
            descripcion='Quisiera conocer los planes mensuales para dos personas.',
        )

    _reserva = ReservasYHorariosTestCase._reserva

    def _responder(self, texto='Tenemos planes desde $50.000 por mes.'):
        return self.client.post(
            reverse('peticiones:responder_consulta', args=[self.consulta.pk]),
            {'respuesta': texto},
        )

    # --- Modelo ---------------------------------------------------------------

    def test_responder_guarda_respuesta_y_evaluador(self):
        self.consulta.responder(self.admin_nivel2, 'Tenemos planes desde $50.000 por mes.')
        self.consulta.refresh_from_db()
        self.assertEqual(self.consulta.estado, Peticion.EstadoPeticion.RESPONDIDA)
        self.assertEqual(self.consulta.respuesta, 'Tenemos planes desde $50.000 por mes.')
        self.assertEqual(self.consulta.evaluado_por, self.admin_nivel2)
        self.assertIsNotNone(self.consulta.fecha_resolucion)

    def test_no_se_responde_dos_veces(self):
        self.consulta.responder(self.admin_nivel2, 'Primera respuesta enviada.')
        with self.assertRaises(ValidationError):
            self.consulta.responder(self.superadmin, 'Segunda respuesta.')

    def test_respuesta_vacia_es_invalida(self):
        with self.assertRaises(ValidationError):
            self.consulta.responder(self.admin_nivel2, '   ')
        self.consulta.refresh_from_db()
        self.assertEqual(self.consulta.estado, Peticion.EstadoPeticion.PENDIENTE)

    def test_consulta_no_se_acepta_ni_deniega(self):
        with self.assertRaises(ValidationError):
            self.consulta.resolver(self.admin_nivel2, Peticion.EstadoPeticion.ACEPTADA)

    def test_reserva_no_se_responde(self):
        reserva = self._reserva(time(10, 0), 2)
        with self.assertRaises(ValidationError):
            reserva.responder(self.admin_nivel2, 'Las reservas no se responden.')

    # --- Vistas ---------------------------------------------------------------

    def test_dashboard_separa_reservas_y_consultas(self):
        reserva = self._reserva(time(10, 0), 2)
        self.client.force_login(self.admin_nivel2)
        respuesta = self.client.get(reverse('peticiones:dashboard_admin'))
        self.assertEqual(list(respuesta.context['peticiones_pendientes']), [reserva])
        self.assertEqual(list(respuesta.context['consultas_pendientes']), [self.consulta])
        self.assertContains(respuesta, 'Bandeja de Consultas')
        self.assertContains(
            respuesta, reverse('peticiones:responder_consulta', args=[self.consulta.pk])
        )

    def test_admin_responde_y_se_envia_correo(self):
        self.client.force_login(self.admin_nivel2)
        respuesta = self._responder()
        self.assertRedirects(
            respuesta,
            reverse('usuarios:redireccion_post_login') + '#bandeja-consultas',
            fetch_redirect_response=False,
        )
        self.consulta.refresh_from_db()
        self.assertEqual(self.consulta.estado, Peticion.EstadoPeticion.RESPONDIDA)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.usuario_comun.email])
        self.assertIn('Tenemos planes desde $50.000', mail.outbox[0].body)

    def test_superadmin_tambien_responde(self):
        self.client.force_login(self.superadmin)
        self._responder()
        self.consulta.refresh_from_db()
        self.assertEqual(self.consulta.evaluado_por, self.superadmin)

    def test_usuario_no_puede_responder(self):
        self.client.force_login(self.usuario_comun)
        self._responder()
        self.consulta.refresh_from_db()
        self.assertEqual(self.consulta.estado, Peticion.EstadoPeticion.PENDIENTE)
        self.assertEqual(len(mail.outbox), 0)

    def test_respuesta_muy_corta_no_se_guarda(self):
        self.client.force_login(self.admin_nivel2)
        self._responder('ok')
        self.consulta.refresh_from_db()
        self.assertEqual(self.consulta.estado, Peticion.EstadoPeticion.PENDIENTE)

    def test_usuario_ve_la_respuesta_en_su_panel(self):
        self.consulta.responder(self.admin_nivel2, 'Tenemos planes desde $50.000 por mes.')
        self.client.force_login(self.usuario_comun)
        respuesta = self.client.get(reverse('usuarios:panel_usuario'))
        self.assertContains(respuesta, 'Respondida')
        self.assertContains(respuesta, 'Tenemos planes desde $50.000 por mes.')


class BajaYReactivacionTestCase(TestCase):
    """Puntos 11 y 12: dar de baja sin perder historial y reactivar cuentas."""

    def setUp(self):
        ReservasYHorariosTestCase.setUp(self)

    _reserva = ReservasYHorariosTestCase._reserva

    def _baja(self, operador, usuario):
        self.client.force_login(operador)
        return self.client.post(reverse('usuarios:eliminar_usuario', args=[usuario.pk]))

    def test_usuario_con_historial_se_desactiva_y_conserva_peticiones(self):
        aceptada = self._reserva(time(10, 0), 2, estado_aceptada=True)
        pendiente = self._reserva(time(15, 0), 1)
        self._baja(self.admin_nivel2, self.usuario_comun)
        self.usuario_comun.refresh_from_db()
        self.assertFalse(self.usuario_comun.is_active)
        aceptada.refresh_from_db()
        pendiente.refresh_from_db()
        self.assertEqual(aceptada.estado, Peticion.EstadoPeticion.ACEPTADA)
        self.assertEqual(pendiente.estado, Peticion.EstadoPeticion.CANCELADA)
        self.assertIn('baja', pendiente.observacion_resolucion)

    def test_usuario_sin_historial_se_elimina(self):
        self._baja(self.admin_nivel2, self.otro_usuario)
        self.assertFalse(CustomUser.objects.filter(pk=self.otro_usuario.pk).exists())

    def test_confirmacion_indica_si_se_desactiva_o_elimina(self):
        self._reserva(time(10, 0), 2)
        self.client.force_login(self.admin_nivel2)
        con_historial = self.client.get(reverse('usuarios:eliminar_usuario', args=[self.usuario_comun.pk]))
        sin_historial = self.client.get(reverse('usuarios:eliminar_usuario', args=[self.otro_usuario.pk]))
        self.assertEqual(con_historial.context['accion'], 'desactivar')
        self.assertEqual(sin_historial.context['accion'], 'eliminar')

    def test_admin_reactiva_un_usuario(self):
        self._reserva(time(10, 0), 2)
        self._baja(self.admin_nivel2, self.usuario_comun)
        respuesta = self.client.post(reverse('usuarios:reactivar_usuario', args=[self.usuario_comun.pk]))
        self.assertEqual(respuesta.status_code, 302)
        self.usuario_comun.refresh_from_db()
        self.assertTrue(self.usuario_comun.is_active)

    def test_admin_no_puede_reactivar_a_otro_admin(self):
        otro_admin = CustomUser.objects.create_user(
            'admin_dos', 'admin2@correo.com', 'PasswordSegura123!', first_name='Ana',
            last_name='Ríos', dni='30111222', nivel_jerarquia=CustomUser.NivelJerarquia.NIVEL_2_ADMIN,
        )
        otro_admin.dar_de_baja()
        self.client.force_login(self.admin_nivel2)
        self.client.post(reverse('usuarios:reactivar_usuario', args=[otro_admin.pk]))
        otro_admin.refresh_from_db()
        self.assertFalse(otro_admin.is_active)
        # El superadministrador sí puede
        self.client.force_login(self.superadmin)
        self.client.post(reverse('usuarios:reactivar_usuario', args=[otro_admin.pk]))
        otro_admin.refresh_from_db()
        self.assertTrue(otro_admin.is_active)

    def test_gestor_muestra_boton_reactivar(self):
        self._reserva(time(10, 0), 2)
        self.usuario_comun.dar_de_baja()
        self.client.force_login(self.admin_nivel2)
        respuesta = self.client.get(reverse('peticiones:dashboard_admin'))
        self.assertContains(
            respuesta, reverse('usuarios:reactivar_usuario', args=[self.usuario_comun.pk])
        )

    def test_login_de_cuenta_dada_de_baja_explica_el_motivo(self):
        self.usuario_comun.dar_de_baja()
        respuesta = self.client.post(reverse('usuarios:acceso_usuario'), {
            'email': self.usuario_comun.email,
            'password': 'PasswordSegura123!',
        })
        self.assertContains(respuesta, 'fue dada de baja')
        # Con clave incorrecta no se revela nada
        respuesta = self.client.post(reverse('usuarios:acceso_usuario'), {
            'email': self.usuario_comun.email,
            'password': 'otra-clave',
        })
        self.assertNotContains(respuesta, 'fue dada de baja')


class ConfiguracionYEspaciosTestCase(TestCase):
    """Puntos 13 y 14: horario editable y aviso al deshabilitar un espacio."""

    def setUp(self):
        ReservasYHorariosTestCase.setUp(self)
        self.empresa = ConfiguracionEmpresa.objects.create(
            nombre_comercial='MiOfi La Plata', razon_social='MiOfi Espacios S.A.',
            cuit='30-71234567-9', eslogan_bienvenida='Bienvenido a tu espacio profesional',
            descripcion_institucional='Empresa de gestión de espacios de trabajo colaborativo en La Plata.',
            direccion_sede='Av. 7 N° 842, La Plata', telefono_contacto='+54 221 425-8900',
            email_institucional='contacto@miofi.com.ar',
            hora_apertura=time(8, 0), hora_cierre=time(20, 0),
        )

    _reserva = ReservasYHorariosTestCase._reserva

    def _datos_empresa(self, **cambios):
        datos = {
            'nombre_comercial': self.empresa.nombre_comercial,
            'eslogan_bienvenida': self.empresa.eslogan_bienvenida,
            'descripcion_institucional': self.empresa.descripcion_institucional,
            'direccion_sede': self.empresa.direccion_sede,
            'telefono_contacto': self.empresa.telefono_contacto,
            'email_institucional': self.empresa.email_institucional,
            'hora_apertura': '08:00',
            'hora_cierre': '20:00',
        }
        datos.update(cambios)
        return datos

    def test_superadmin_cambia_el_horario_de_atencion(self):
        self.client.force_login(self.superadmin)
        self.client.post(reverse('base:editar_bienvenida'), self._datos_empresa(hora_cierre='22:00'))
        self.empresa.refresh_from_db()
        self.assertEqual(self.empresa.hora_cierre, time(22, 0))

    def test_avisa_reservas_que_quedan_fuera_del_nuevo_horario(self):
        reserva = self._reserva(time(17, 0), 2, estado_aceptada=True)
        self.client.force_login(self.superadmin)
        respuesta = self.client.post(
            reverse('base:editar_bienvenida'), self._datos_empresa(hora_cierre='18:00'), follow=True
        )
        self.assertContains(respuesta, f'#{reserva.pk}')
        self.assertContains(respuesta, 'fuera del nuevo horario')

    def test_horario_invertido_no_se_guarda(self):
        self.client.force_login(self.superadmin)
        self.client.post(
            reverse('base:editar_bienvenida'),
            self._datos_empresa(hora_apertura='20:00', hora_cierre='08:00'),
        )
        self.empresa.refresh_from_db()
        self.assertEqual(self.empresa.hora_apertura, time(8, 0))

    def test_administrador_no_edita_la_configuracion(self):
        self.client.force_login(self.admin_nivel2)
        self.client.post(reverse('base:editar_bienvenida'), self._datos_empresa(hora_cierre='22:00'))
        self.empresa.refresh_from_db()
        self.assertEqual(self.empresa.hora_cierre, time(20, 0))

    def test_deshabilitar_espacio_avisa_reservas_futuras(self):
        self._reserva(time(10, 0), 2, estado_aceptada=True)
        self._reserva(time(15, 0), 1)
        self.client.force_login(self.admin_nivel2)
        respuesta = self.client.post(
            reverse('espacios:alternar_disponibilidad', args=[self.espacio.pk]), follow=True
        )
        self.assertContains(respuesta, '1 reserva(s) aceptada(s) y 1 pendiente(s)')

    def test_deshabilitar_espacio_sin_reservas_no_avisa(self):
        self.client.force_login(self.admin_nivel2)
        respuesta = self.client.post(
            reverse('espacios:alternar_disponibilidad', args=[self.espacio.pk]), follow=True
        )
        self.assertNotContains(respuesta, 'reserva(s) aceptada(s)')


class LimpiezaTestCase(TestCase):
    """Puntos 15 a 19: vocabulario, script unificado y configuración segura."""

    def setUp(self):
        JerarquiaYPeticionesTestCase.setUp(self)

    def test_etiquetas_de_rol_sin_niveles_ni_comun(self):
        etiquetas = dict(CustomUser.NivelJerarquia.choices).values()
        self.assertEqual(list(etiquetas), ['Usuario', 'Administrador', 'Superadministrador'])

    def test_script_de_contrasena_se_carga_una_sola_vez(self):
        respuesta = self.client.get(reverse('usuarios:registro_usuario'))
        html = respuesta.content.decode()
        self.assertEqual(html.count('js/contrasena.js'), 1)
        self.assertNotIn('<style>', html)
        self.assertEqual(html.count('data-toggle-password'), 2)

    def test_pagina_no_se_puede_mostrar_en_iframe(self):
        respuesta = self.client.get(reverse('base:landing'))
        self.assertEqual(respuesta.headers.get('X-Frame-Options'), 'DENY')

    def test_errores_de_alta_usan_la_etiqueta_del_campo(self):
        self.client.force_login(self.admin_nivel2)
        respuesta = self.client.post(reverse('usuarios:crear_usuario'), {
            'username': 'nuevo', 'first_name': 'Ana', 'last_name': 'Pérez',
            'email': 'nuevo@correo.com', 'dni': '123', 'nivel_jerarquia': 1,
            'password1': 'ClaveSegura!2026', 'password2': 'ClaveSegura!2026',
        }, follow=True)
        textos = [str(m) for m in respuesta.context['messages']]
        self.assertTrue(any(t.startswith('DNI:') for t in textos), textos)
        self.assertFalse(any('(dni)' in t for t in textos))
