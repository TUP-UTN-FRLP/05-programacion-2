"""Pruebas unitarias para la aplicación espacios."""

from decimal import Decimal
from django.core.exceptions import ValidationError
from django.test import TestCase
from .models import EspacioTrabajo


class EspacioTrabajoTestCase(TestCase):
    """Prueba las reglas de validación de los espacios físicos del coworking."""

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
