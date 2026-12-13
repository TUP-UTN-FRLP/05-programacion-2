"""
Pruebas de los modelos, de las reglas de negocio y del comando cargar_demo
de la app usuarios.

Cada validación se prueba con un caso válido y uno inválido, y cada regla
de servicios.py con el caso que se permite y el que se rechaza.
Las pruebas de vistas y plantillas están en test_vistas.py.
"""
from datetime import date, timedelta
from decimal import Decimal
from io import StringIO

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db.models import ProtectedError
from django.test import TestCase
from django.utils import timezone

from . import servicios
from .models import Cuota, Socio


def crear_socio(**datos):
    """Crea un socio válido; los parámetros reemplazan los datos por defecto."""
    valores = {
        'dni': '40111222',
        'nombre': 'Ana',
        'apellido': 'Paz',
        'email': 'ana@ejemplo.com',
        'fecha_nacimiento': date(2000, 5, 1),
    }
    valores.update(datos)
    return Socio.objects.create(**valores)


class SocioModelTest(TestCase):

    def socio_sin_guardar(self, **datos):
        valores = {
            'dni': '41222333',
            'nombre': 'Carla',
            'apellido': 'Ruiz',
            'email': 'carla@ejemplo.com',
            'fecha_nacimiento': date(1999, 3, 10),
        }
        valores.update(datos)
        return Socio(**valores)

    def test_socio_con_datos_validos_pasa_la_validacion(self):
        self.socio_sin_guardar().full_clean()

    def test_dni_con_letras_es_invalido(self):
        with self.assertRaises(ValidationError):
            self.socio_sin_guardar(dni='40abc123').full_clean()

    def test_dni_con_menos_de_siete_digitos_es_invalido(self):
        with self.assertRaises(ValidationError):
            self.socio_sin_guardar(dni='123456').full_clean()

    def test_nombre_con_tildes_y_apostrofe_es_valido(self):
        self.socio_sin_guardar(nombre='José María', apellido="O'Neill").full_clean()

    def test_nombre_con_numeros_es_invalido(self):
        with self.assertRaises(ValidationError):
            self.socio_sin_guardar(nombre='R2D2').full_clean()

    def test_fecha_de_nacimiento_futura_es_invalida(self):
        manana = timezone.localdate() + timedelta(days=1)
        with self.assertRaises(ValidationError):
            self.socio_sin_guardar(fecha_nacimiento=manana).full_clean()

    def test_edad_se_calcula_con_la_fecha_de_nacimiento(self):
        hoy = timezone.localdate()
        socio = self.socio_sin_guardar(fecha_nacimiento=date(hoy.year - 20, 1, 1))
        self.assertEqual(socio.edad, 20)

    def test_socio_con_cuota_vencida_impaga_es_deudor(self):
        socio = crear_socio()
        Cuota.objects.create(
            socio=socio,
            periodo='11/2026',
            monto=Decimal('25000'),
            fecha_vencimiento=timezone.localdate() - timedelta(days=1),
        )
        self.assertTrue(socio.es_deudor)

    def test_socio_con_cuota_sin_vencer_no_es_deudor(self):
        socio = crear_socio()
        Cuota.objects.create(
            socio=socio,
            periodo='12/2026',
            monto=Decimal('25000'),
            fecha_vencimiento=timezone.localdate() + timedelta(days=1),
        )
        self.assertFalse(socio.es_deudor)

    def test_no_se_puede_borrar_un_socio_con_cuotas(self):
        socio = crear_socio()
        Cuota.objects.create(
            socio=socio,
            periodo='12/2026',
            monto=Decimal('25000'),
            fecha_vencimiento=timezone.localdate(),
        )
        with self.assertRaises(ProtectedError):
            socio.delete()


class CuotaModelTest(TestCase):

    def setUp(self):
        self.socio = crear_socio()

    def cuota_sin_guardar(self, **datos):
        valores = {
            'socio': self.socio,
            'periodo': '12/2026',
            'monto': Decimal('25000'),
            'fecha_vencimiento': date(2026, 12, 20),
        }
        valores.update(datos)
        return Cuota(**valores)

    def test_cuota_con_datos_validos_pasa_la_validacion(self):
        self.cuota_sin_guardar().full_clean()

    def test_periodo_con_guion_es_invalido(self):
        with self.assertRaises(ValidationError):
            self.cuota_sin_guardar(periodo='12-2026').full_clean()

    def test_periodo_con_mes_trece_es_invalido(self):
        with self.assertRaises(ValidationError):
            self.cuota_sin_guardar(periodo='13/2026').full_clean()

    def test_monto_cero_es_invalido(self):
        with self.assertRaises(ValidationError):
            self.cuota_sin_guardar(monto=Decimal('0')).full_clean()

    def test_cuota_pagada_sin_fecha_de_pago_es_invalida(self):
        with self.assertRaises(ValidationError):
            self.cuota_sin_guardar(pagada=True).full_clean()

    def test_fecha_de_pago_sin_marcar_pagada_es_invalida(self):
        with self.assertRaises(ValidationError):
            self.cuota_sin_guardar(fecha_pago=timezone.localdate()).full_clean()

    def test_cuota_impaga_con_vencimiento_pasado_esta_vencida(self):
        cuota = self.cuota_sin_guardar(fecha_vencimiento=timezone.localdate() - timedelta(days=1))
        self.assertTrue(cuota.esta_vencida)


class ServiciosTest(TestCase):

    def setUp(self):
        self.socio = crear_socio()

    def nueva_cuota(self, socio=None, periodo='12/2026'):
        return Cuota(
            socio=socio or self.socio,
            periodo=periodo,
            monto=Decimal('25000'),
            fecha_vencimiento=date(2026, 12, 20),
        )

    def test_genera_cuota_para_un_socio_activo(self):
        cuota = servicios.generar_cuota(self.nueva_cuota())
        self.assertIsNotNone(cuota.pk)

    def test_no_genera_cuota_para_un_socio_dado_de_baja(self):
        de_baja = crear_socio(dni='38999111', email='beto@ejemplo.com', activo=False)
        with self.assertRaises(ValidationError):
            servicios.generar_cuota(self.nueva_cuota(socio=de_baja))
        self.assertEqual(Cuota.objects.count(), 0)

    def test_no_genera_dos_cuotas_del_mismo_periodo(self):
        servicios.generar_cuota(self.nueva_cuota())
        with self.assertRaises(ValidationError):
            servicios.generar_cuota(self.nueva_cuota())
        self.assertEqual(Cuota.objects.count(), 1)

    def test_registrar_pago_marca_la_cuota_con_la_fecha_de_hoy(self):
        cuota = servicios.generar_cuota(self.nueva_cuota())
        servicios.registrar_pago(cuota)
        cuota.refresh_from_db()
        self.assertTrue(cuota.pagada)
        self.assertEqual(cuota.fecha_pago, timezone.localdate())

    def test_no_se_registra_dos_veces_el_mismo_pago(self):
        cuota = servicios.generar_cuota(self.nueva_cuota())
        servicios.registrar_pago(cuota)
        with self.assertRaises(ValidationError):
            servicios.registrar_pago(cuota)


class CargarDemoTest(TestCase):

    def test_carga_socios_y_cuotas_validos(self):
        call_command('cargar_demo', stdout=StringIO())
        self.assertEqual(Socio.objects.count(), 10)
        self.assertTrue(Cuota.objects.filter(pagada=False).exists())
        for cuota in Cuota.objects.all():
            cuota.full_clean()

    def test_correrlo_dos_veces_no_duplica_datos(self):
        call_command('cargar_demo', stdout=StringIO())
        cuotas = Cuota.objects.count()
        call_command('cargar_demo', stdout=StringIO())
        self.assertEqual(Socio.objects.count(), 10)
        self.assertEqual(Cuota.objects.count(), cuotas)
