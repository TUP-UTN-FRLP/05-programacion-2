from io import StringIO

from django.core.management import call_command
from django.db.models import F
from django.test import TestCase

from medicamentos.models import Medicamento
from movimientos.models import MovimientoStock
from proveedores.models import Proveedor


def ejecutar_cargar_demo():
    call_command("cargar_demo", stdout=StringIO())


def saldos():
    return dict(Medicamento.objects.values_list("nombre", "stock"))


class CargarDemoTests(TestCase):

    def test_carga_el_volumen_acordado(self):
        ejecutar_cargar_demo()

        self.assertEqual(Medicamento.objects.count(), 30)
        self.assertEqual(Proveedor.objects.filter(activo=True).count(), 6)
        self.assertEqual(Proveedor.objects.filter(activo=False).count(), 2)
        self.assertEqual(
            MovimientoStock.objects.filter(tipo=MovimientoStock.Tipo.ENTRADA).count(), 25
        )
        self.assertEqual(
            MovimientoStock.objects.filter(tipo=MovimientoStock.Tipo.SALIDA).count(), 20
        )

    def test_deja_los_casos_de_stock_para_la_demo(self):
        ejecutar_cargar_demo()

        bajo_minimo = Medicamento.objects.filter(stock__lt=F("stock_minimo"))
        self.assertEqual(bajo_minimo.count(), 5)
        self.assertEqual(bajo_minimo.filter(stock=0).count(), 3)
        self.assertEqual(
            Medicamento.objects.filter(stock=F("stock_minimo")).count(), 1
        )
        paracetamol = Medicamento.objects.get(nombre="Paracetamol 500 mg")
        self.assertEqual(paracetamol.proveedores.count(), 2)

    def test_segunda_ejecucion_no_duplica_ni_cambia_saldos(self):
        ejecutar_cargar_demo()
        saldos_iniciales = saldos()
        movimientos = MovimientoStock.objects.count()
        proveedores = Proveedor.objects.count()

        ejecutar_cargar_demo()

        self.assertEqual(saldos(), saldos_iniciales)
        self.assertEqual(MovimientoStock.objects.count(), movimientos)
        self.assertEqual(Proveedor.objects.count(), proveedores)
        self.assertEqual(Medicamento.objects.count(), 30)

    def test_proveedores_inactivos_conservan_historial(self):
        ejecutar_cargar_demo()

        for proveedor in Proveedor.objects.filter(activo=False):
            with self.subTest(proveedor=proveedor.razon_social):
                self.assertTrue(proveedor.medicamentos.exists())
                self.assertTrue(proveedor.movimientos.exists())

    def test_no_borra_datos_existentes(self):
        propio = Proveedor.objects.create(
            razon_social="Proveedor Propio S.A.", cuit="30000000015"
        )

        ejecutar_cargar_demo()

        self.assertTrue(Proveedor.objects.filter(pk=propio.pk).exists())