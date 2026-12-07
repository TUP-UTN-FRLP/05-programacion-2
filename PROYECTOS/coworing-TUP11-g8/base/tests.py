"""Pruebas unitarias para la aplicación base."""

from datetime import time
from django.core.exceptions import ValidationError
from django.test import TestCase
from .models import ConfiguracionEmpresa


class ConfiguracionEmpresaTestCase(TestCase):
    """Verifica las validaciones de modelo y la carga de la Landing Page."""

    def test_horario_invalido_lanza_error(self):
        """Comprueba que un horario de cierre anterior al de apertura sea rechazado por clean()."""
        empresa = ConfiguracionEmpresa(
            nombre_comercial='NexoWork La Plata',
            razon_social='NexoWork Espacios Colaborativos S.A.',
            cuit='30-71234567-9',
            eslogan_bienvenida='Bienvenido a tu espacio profesional en La Plata',
            descripcion_institucional=(
                'Somos una empresa líder en gestión de espacios de trabajo colaborativo, '
                'oficinas privadas y salas de directorio equipadas con tecnología de punta.'
            ),
            direccion_sede='Av. 7 N° 842 entre 48 y 49, La Plata',
            telefono_contacto='+54 221 425-8900',
            email_institucional='contacto@nexowork.com.ar',
            hora_apertura=time(18, 0),
            hora_cierre=time(9, 0),
        )
        with self.assertRaises(ValidationError):
            empresa.save()

    def test_landing_page_publica_responde_200(self):
        """Verifica que la raíz del sitio sea pública y contenga el botón de Acceso."""
        respuesta = self.client.get('/')
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Acceso')


class CargarDemoTestCase(TestCase):
    """El comando de carga demo debe correr completo sobre una base vacía."""

    def test_cargar_demo_crea_datos_validos(self):
        from django.core.management import call_command
        from io import StringIO
        from peticiones.models import Peticion

        call_command('cargar_demo', stdout=StringIO())
        self.assertTrue(ConfiguracionEmpresa.objects.exists())
        tipos = set(Peticion.objects.values_list('tipo', flat=True))
        self.assertEqual(tipos, {'RESERVA_ESPACIO', 'CONSULTA_GENERAL'})
        self.assertTrue(Peticion.objects.filter(estado='RESPONDIDA').exists())
        # Correrlo dos veces no debe fallar ni duplicar peticiones
        cantidad = Peticion.objects.count()
        call_command('cargar_demo', stdout=StringIO())
        self.assertEqual(Peticion.objects.count(), cantidad)
