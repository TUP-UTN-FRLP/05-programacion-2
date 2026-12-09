from io import StringIO

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase

from avisos.models import Aviso
from clases.models import Clase
from .models import Socio


class CargarDemoTests(TestCase):
    def test_carga_los_datos_y_no_los_duplica(self):
        for vez in range(2):
            call_command('cargar_demo', stdout=StringIO())
        self.assertEqual(Socio.objects.count(), 20)
        self.assertEqual(Clase.objects.count(), 10)
        self.assertEqual(Aviso.objects.count(), 3)
        self.assertTrue(User.objects.get(username='entrenador').is_staff)
        self.assertFalse(Socio.objects.get(dni='32333444').activo)
