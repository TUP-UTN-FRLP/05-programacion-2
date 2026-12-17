# Pruebas del modelo Medicamento
# - Detectar stock bajo.
# - Reconocer stock suficiente.
# - Rechazar un stock mínimo igual a cero.

# Pruebas del formulario MedicamentoForm
# - Validar que el nombre sea obligatorio.
# - Rechazar stock negativo.
# - Verificar el stock igual al mínimo.

# Pruebas de las vistas
# - Verificar el listado de medicamentos.
# - Verificar la creación de un medicamento.
# - Verificar la modificación de un medicamento.
# - Verificar la eliminación de un medicamento.

from django.test import TestCase
from django.core.exceptions import ValidationError
from django.urls import reverse
from movimientos.servicios import registrar_salida

from .models import Medicamento
from .forms import MedicamentoForm
from proveedores.models import Proveedor


class MedicamentoTests(TestCase):

    def setUp(self):
        self.medicamento = Medicamento.objects.create(
            nombre="Paracetamol",
            laboratorio="Bagó",
            stock=4,
            stock_minimo=5
        )

        self.proveedor1 = Proveedor.objects.create(
            razon_social="FarmaSur S.R.L.",
            cuit="30000000015"
        )

        self.proveedor2 = Proveedor.objects.create(
            razon_social="MediPlata S.A.",
            cuit="30000000023"
        )

    def test_stock_bajo(self):
        self.assertTrue(self.medicamento.stock_bajo)

    def test_stock_suficiente(self):
        self.medicamento.stock = 10
        self.assertFalse(self.medicamento.stock_bajo)

    def test_stock_minimo_cero(self):
        self.medicamento.stock_minimo = 0

        with self.assertRaises(ValidationError):
            self.medicamento.full_clean()

    def test_formulario_sin_nombre(self):
        datos = {
            "nombre": "",
            "laboratorio": "Bagó",
            "stock": 10,
            "stock_minimo": 5
        }

        formulario = MedicamentoForm(data=datos)
        self.assertFalse(formulario.is_valid())

    def test_formulario_stock_negativo(self):
        datos = {
            "nombre": "Ibuprofeno",
            "laboratorio": "Bayer",
            "stock": -3,
            "stock_minimo": 5
        }

        formulario = MedicamentoForm(data=datos)
        self.assertFalse(formulario.is_valid())

    def test_listar_medicamentos(self):
        respuesta = self.client.get(reverse("medicamentos:lista"))

        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "medicamentos/lista.html")
        self.assertContains(respuesta, "Paracetamol")

    def test_crear_medicamento(self):
        datos = {
            "nombre": "Ibuprofeno",
            "laboratorio": "Bayer",
            "stock": 20,
            "stock_minimo": 5
        }

        respuesta = self.client.post(reverse("medicamentos:crear"), datos)

        self.assertRedirects(respuesta, reverse("medicamentos:lista"))
        self.assertTrue(Medicamento.objects.filter(nombre="Ibuprofeno").exists())

    def test_editar_medicamento(self):
        datos = {
            "nombre": "Paracetamol 500mg",
            "laboratorio": "Bagó",
            "stock": 15,
            "stock_minimo": 8
        }

        respuesta = self.client.post(
            reverse("medicamentos:editar", args=[self.medicamento.pk]),
            datos
        )

        self.assertRedirects(respuesta, reverse("medicamentos:lista"))

        self.medicamento.refresh_from_db()

        self.assertEqual(self.medicamento.nombre, "Paracetamol 500mg")
        self.assertEqual(self.medicamento.stock, 4)
        self.assertEqual(self.medicamento.stock_minimo, 8)

    def test_eliminar_medicamento(self):
        respuesta = self.client.post(
            reverse("medicamentos:eliminar", args=[self.medicamento.pk])
        )

        self.assertRedirects(respuesta, reverse("medicamentos:lista"))

        self.assertFalse(
            Medicamento.objects.filter(pk=self.medicamento.pk).exists()
        )

    def test_crear_medicamento_datos_invalidos(self):
        datos = {
            "nombre": "Ibuprofeno",
            "laboratorio": "Bayer",
            "stock": -5,
            "stock_minimo": 3
        }

        respuesta = self.client.post(reverse("medicamentos:crear"), datos)

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("stock", respuesta.context["form"].errors)
        self.assertFalse(
            Medicamento.objects.filter(nombre="Ibuprofeno").exists()
        )

    def test_stock_igual_al_minimo(self):
        self.medicamento.stock = 5
        self.medicamento.stock_minimo = 5

        self.assertFalse(self.medicamento.stock_bajo)

    def test_detalle_medicamento(self):
        respuesta = self.client.get(
            reverse("medicamentos:detalle", args=[self.medicamento.pk])
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "medicamentos/detalle.html")
        self.assertContains(respuesta, "Paracetamol")
        self.assertContains(respuesta, "Bagó")
        self.assertContains(respuesta, "Stock bajo")
        self.assertContains(respuesta, "Reposición recomendada")

    # PRUEBAS DE LA RELACIÓN CON PROVEEDORES

    def test_asociar_varios_proveedores(self):
        self.medicamento.proveedores.add(
            self.proveedor1,
            self.proveedor2
        )

        self.assertEqual(self.medicamento.proveedores.count(), 2)

        self.assertIn(
            self.proveedor1,
            self.medicamento.proveedores.all()
        )

        self.assertIn(
            self.proveedor2,
            self.medicamento.proveedores.all()
        )

    def test_medicamento_sin_proveedores(self):
        datos = {
            "nombre": "Ibuprofeno",
            "laboratorio": "Bayer",
            "stock": 10,
            "stock_minimo": 5
        }

        formulario = MedicamentoForm(data=datos)

        self.assertTrue(formulario.is_valid())

        medicamento = formulario.save()

        self.assertEqual(medicamento.proveedores.count(), 0)

    def test_consultar_medicamentos_desde_proveedor(self):
        self.medicamento.proveedores.add(self.proveedor1)

        self.assertIn(
            self.medicamento,
            self.proveedor1.medicamentos.all()
        )

        self.assertNotIn(
            self.medicamento,
            self.proveedor2.medicamentos.all()
        )

    def test_filtrar_medicamentos_por_proveedor(self):
        self.medicamento.proveedores.add(self.proveedor1)

        otro_medicamento = Medicamento.objects.create(
            nombre="Ibuprofeno",
            laboratorio="Bayer",
            stock=10,
            stock_minimo=5
        )

        otro_medicamento.proveedores.add(self.proveedor2)

        respuesta = self.client.get(
            reverse("medicamentos:lista"),
            {"proveedor": self.proveedor1.pk}
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Paracetamol")
        self.assertNotContains(respuesta, "Ibuprofeno")

    def test_no_asociar_proveedor_inactivo(self):
        self.proveedor1.activo = False
        self.proveedor1.save()

        datos = {
            "nombre": "Ibuprofeno",
            "laboratorio": "Bayer",
            "stock": 10,
            "stock_minimo": 5,
            "proveedores": [self.proveedor1.pk]
        }

        formulario = MedicamentoForm(data=datos)

        self.assertFalse(formulario.is_valid())
        self.assertIn("proveedores", formulario.errors)

    def test_conservar_proveedor_inactivo_al_editar(self):
        self.medicamento.proveedores.add(
            self.proveedor1,
            self.proveedor2
        )

        self.proveedor1.activo = False
        self.proveedor1.save()

        datos = {
            "nombre": "Paracetamol",
            "laboratorio": "Bagó",
            "stock_minimo": 8,
            "proveedores": [self.proveedor2.pk]
        }

        formulario = MedicamentoForm(
            data=datos,
            instance=self.medicamento
        )

        self.assertTrue(formulario.is_valid(), formulario.errors)

        formulario.save()

        self.medicamento.refresh_from_db()

        self.assertIn(
            self.proveedor1,
            self.medicamento.proveedores.all()
        )

        self.assertIn(
            self.proveedor2,
            self.medicamento.proveedores.all()
        )

        self.assertEqual(self.medicamento.stock_minimo, 8)

    def test_no_eliminar_medicamento_con_movimientos(self):
        registrar_salida(self.medicamento, 1)

        respuesta = self.client.post(
            reverse("medicamentos:eliminar", args=[self.medicamento.pk]),
            follow=True
        )

        self.assertRedirects(respuesta, reverse("medicamentos:lista"))

        self.assertTrue(
            Medicamento.objects.filter(pk=self.medicamento.pk).exists()
        )

        self.assertContains(
            respuesta,
            "No se puede eliminar el medicamento porque "
            "tiene movimientos de stock asociados."
        )
    def test_filtrar_stock_bajo(self):
        Medicamento.objects.create(
            nombre="Ibuprofeno",
            laboratorio="Bayer",
            stock=20,
            stock_minimo=5
        )

        respuesta = self.client.get(
            reverse("medicamentos:lista"),
            {"stock_bajo": "1"}
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Paracetamol")
        self.assertNotContains(respuesta, "Ibuprofeno")

    def test_filtrar_proveedor_y_stock_bajo(self):
        self.medicamento.proveedores.add(self.proveedor1)

        otro_medicamento = Medicamento.objects.create(
            nombre="Ibuprofeno",
            laboratorio="Bayer",
            stock=2,
            stock_minimo=5
        )

        otro_medicamento.proveedores.add(self.proveedor2)

        respuesta = self.client.get(
            reverse("medicamentos:lista"),
            {
                "proveedor": self.proveedor1.pk,
                "stock_bajo": "1"
            }
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Paracetamol")
        self.assertNotContains(respuesta, "Ibuprofeno")

    # PRUEBAS DE STOCK OBJETIVO Y COMPRA SUGERIDA

    def test_stock_objetivo_menor_al_minimo(self):
        self.medicamento.stock_minimo = 5
        self.medicamento.stock_objetivo = 3

        with self.assertRaises(ValidationError):
            self.medicamento.full_clean()

    def test_stock_objetivo_igual_al_minimo(self):
        self.medicamento.stock_minimo = 5
        self.medicamento.stock_objetivo = 5

        self.medicamento.full_clean()

        self.assertEqual(self.medicamento.compra_sugerida, 1)

    def test_compra_sugerida_stock_bajo(self):
        self.medicamento.stock = 4
        self.medicamento.stock_minimo = 5
        self.medicamento.stock_objetivo = 20

        self.assertEqual(self.medicamento.compra_sugerida, 16)

    def test_compra_sugerida_stock_suficiente(self):
        self.medicamento.stock = 10
        self.medicamento.stock_minimo = 5
        self.medicamento.stock_objetivo = 20

        self.assertEqual(self.medicamento.compra_sugerida, 0)

    def test_compra_sugerida_stock_cero(self):
        self.medicamento.stock = 0
        self.medicamento.stock_minimo = 5
        self.medicamento.stock_objetivo = 20

        self.assertEqual(self.medicamento.compra_sugerida, 20)

    def test_compra_sugerida_sin_stock_objetivo(self):
        self.medicamento.stock = 4
        self.medicamento.stock_minimo = 5
        self.medicamento.stock_objetivo = None

        self.assertIsNone(self.medicamento.compra_sugerida)