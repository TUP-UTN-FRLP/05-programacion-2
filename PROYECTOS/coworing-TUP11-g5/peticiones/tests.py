"""
Pruebas unitarias integrales de jerarquía de usuarios, permisos y resolución de peticiones.
"""

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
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
            email='super@nexowork.com.ar',
            dni='25111222',
            nivel_jerarquia=CustomUser.NivelJerarquia.NIVEL_3_SUPERADMIN,
            legajo_staff='SUP-0001',
            codigo_seguridad_staff='SUPER-UTN-2026',
        )
        self.admin_nivel2 = CustomUser.objects.create_user(
            username='admin_sede',
            password='PasswordSegura123!',
            first_name='Lucía',
            last_name='Fernández',
            email='admin@nexowork.com.ar',
            dni='32333444',
            nivel_jerarquia=CustomUser.NivelJerarquia.NIVEL_2_ADMIN,
            legajo_staff='ADM-1001',
            codigo_seguridad_staff='STAFF-2026',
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

    def test_nivel2_no_puede_crear_ni_eliminar_nivel3(self):
        """Comprueba que un Administrador (Nivel 2) no pueda gestionar un Superadministrador (Nivel 3)."""
        self.assertFalse(self.admin_nivel2.puede_gestionar_usuario(self.superadmin))
        self.assertTrue(self.admin_nivel2.puede_gestionar_usuario(self.usuario_comun))

        with self.assertRaises(ValidationError):
            nuevo_super = CustomUser(
                username='intento_ilegal',
                first_name='Pedro',
                last_name='Gómez',
                email='ilegal@nexowork.com.ar',
                dni='38999888',
                nivel_jerarquia=CustomUser.NivelJerarquia.NIVEL_3_SUPERADMIN,
                legajo_staff='SUP-0099',
                codigo_seguridad_staff='CLAVE-9999',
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
            tipo=Peticion.TipoPeticion.RESERVA_ESPACIO,
            asunto='Reserva de sala para reunión de equipo',
            descripcion='Necesitamos reservar una sala para 6 personas el próximo lunes por la mañana.',
            cantidad_personas=6,
        )
        self.assertEqual(peticion.estado, Peticion.EstadoPeticion.PENDIENTE)

        # Un usuario común NO puede resolver peticiones
        with self.assertRaises(ValidationError):
            peticion.resolver(
                operador_staff=self.usuario_comun,
                nuevo_estado=Peticion.EstadoPeticion.ACEPTADA,
            )

        # El Administrador Nivel 2 sí puede aceptarla
        peticion.resolver(
            operador_staff=self.admin_nivel2,
            nuevo_estado=Peticion.EstadoPeticion.ACEPTADA,
            observacion='Sala reservada y confirmada.',
        )
        peticion.refresh_from_db()
        self.assertEqual(peticion.estado, Peticion.EstadoPeticion.ACEPTADA)
        self.assertEqual(peticion.evaluado_por, self.admin_nivel2)

    def test_acceso_usuario_contiene_enlace_sos_administrador(self):
        """Verifica que la vista de Acceso común contenga la pregunta '¿Sos administrador?'."""
        respuesta = self.client.get(reverse('usuarios:acceso_usuario'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, '¿Sos administrador?')
