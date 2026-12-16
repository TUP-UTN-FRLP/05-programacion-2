from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from medicamentos.models import Medicamento
from proveedores.models import Proveedor

from .models import MovimientoStock
from .servicios import registrar_entrada, registrar_salida


class SalidaStockTests(TestCase):
    """Regla 1: una salida no deja el stock negativo.
    Regla 2: avisar cuando el stock cae por debajo del mínimo."""

    def setUp(self):
        self.medicamento = Medicamento.objects.create(
            nombre="Ibuprofeno 400",
            laboratorio="Laboratorio Demo",
            stock=4,
            stock_minimo=5,
        )

    def test_salida_mayor_al_stock_se_rechaza(self):
        with self.assertRaises(ValidationError):
            registrar_salida(self.medicamento, 5)

        self.medicamento.refresh_from_db()
        self.assertEqual(self.medicamento.stock, 4)
        self.assertEqual(MovimientoStock.objects.count(), 0)

    def test_salida_valida_descuenta_stock_y_avisa_bajo_minimo(self):
        movimiento, stock_bajo = registrar_salida(self.medicamento, 1)

        self.medicamento.refresh_from_db()
        self.assertEqual(self.medicamento.stock, 3)
        self.assertEqual(MovimientoStock.objects.count(), 1)
        self.assertEqual(movimiento.tipo, MovimientoStock.Tipo.SALIDA)
        self.assertTrue(stock_bajo)

    def test_salida_que_deja_stock_igual_al_minimo_no_avisa(self):
        self.medicamento.stock = 6
        self.medicamento.save()

        movimiento, stock_bajo = registrar_salida(self.medicamento, 1)

        self.medicamento.refresh_from_db()
        self.assertEqual(self.medicamento.stock, 5)
        self.assertFalse(stock_bajo)

    def test_salida_con_cantidad_cero_se_rechaza(self):
        with self.assertRaises(ValidationError):
            registrar_salida(self.medicamento, 0)

        self.medicamento.refresh_from_db()
        self.assertEqual(self.medicamento.stock, 4)
        self.assertEqual(MovimientoStock.objects.count(), 0)


class EntradaStockTests(TestCase):
    """Regla 3: una entrada exige un proveedor activo y asociado al medicamento."""

    def setUp(self):
        self.medicamento = Medicamento.objects.create(
            nombre="Amoxicilina 500",
            laboratorio="Laboratorio Demo",
            stock=4,
            stock_minimo=5,
        )
        self.proveedor = Proveedor.objects.create(
            razon_social="Droguería A",
            cuit="20123456786",
        )
        self.medicamento.proveedores.add(self.proveedor)

    def test_entrada_valida_suma_stock_y_guarda_proveedor(self):
        movimiento = registrar_entrada(self.medicamento, 10, self.proveedor)

        self.medicamento.refresh_from_db()
        self.assertEqual(self.medicamento.stock, 14)
        self.assertEqual(MovimientoStock.objects.count(), 1)
        self.assertEqual(movimiento.tipo, MovimientoStock.Tipo.ENTRADA)
        self.assertEqual(movimiento.proveedor, self.proveedor)

    def test_entrada_sin_proveedor_se_rechaza(self):
        with self.assertRaises(ValidationError):
            registrar_entrada(self.medicamento, 10, None)

        self.medicamento.refresh_from_db()
        self.assertEqual(self.medicamento.stock, 4)
        self.assertEqual(MovimientoStock.objects.count(), 0)

    def test_entrada_de_proveedor_no_asociado_se_rechaza(self):
        otro_proveedor = Proveedor.objects.create(
            razon_social="Droguería B",
            cuit="30712345671",
        )

        with self.assertRaises(ValidationError):
            registrar_entrada(self.medicamento, 10, otro_proveedor)

        self.medicamento.refresh_from_db()
        self.assertEqual(self.medicamento.stock, 4)

    def test_entrada_de_proveedor_inactivo_se_rechaza(self):
        self.proveedor.activo = False
        self.proveedor.save()

        with self.assertRaises(ValidationError):
            registrar_entrada(self.medicamento, 10, self.proveedor)

        self.medicamento.refresh_from_db()
        self.assertEqual(self.medicamento.stock, 4)


class ValidacionesMovimientoTests(TestCase):
    """Validaciones del modelo MovimientoStock (clean y validadores de campo)."""

    def setUp(self):
        self.medicamento = Medicamento.objects.create(
            nombre="Paracetamol 500",
            laboratorio="Laboratorio Demo",
            stock=10,
            stock_minimo=5,
        )

    def test_fecha_futura_es_invalida(self):
        movimiento = MovimientoStock(
            medicamento=self.medicamento,
            tipo=MovimientoStock.Tipo.SALIDA,
            cantidad=1,
            fecha=timezone.now() + timedelta(days=1),
        )

        with self.assertRaises(ValidationError):
            movimiento.full_clean()

    def test_cantidad_negativa_es_invalida(self):
        movimiento = MovimientoStock(
            medicamento=self.medicamento,
            tipo=MovimientoStock.Tipo.SALIDA,
            cantidad=-3,
        )

        with self.assertRaises(ValidationError):
            movimiento.full_clean()

            
class RegistrarMovimientoVistaTests(TestCase):
    """Pantalla de alta en dos pasos y validaciones del backend."""

    def setUp(self):
        self.paracetamol = Medicamento.objects.create(
            nombre="Paracetamol 500",
            laboratorio="Laboratorio Demo",
            stock=10,
            stock_minimo=5,
        )
        self.sin_proveedores = Medicamento.objects.create(
            nombre="Diclofenac 75",
            laboratorio="Laboratorio Demo",
            stock=10,
            stock_minimo=5,
        )
        self.activo = Proveedor.objects.create(razon_social="Droguería A", cuit="20123456786")
        self.inactivo = Proveedor.objects.create(
            razon_social="Droguería B", cuit="30712345671", activo=False
        )
        self.no_asociado = Proveedor.objects.create(razon_social="Droguería C", cuit="20111111112")
        self.paracetamol.proveedores.add(self.activo, self.inactivo)
        self.url = reverse("movimientos:crear")

    def test_paso_1_pide_tipo_y_medicamento(self):
        respuesta = self.client.get(self.url)

        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "movimientos/movimiento_elegir.html")

    def test_entrada_muestra_solo_proveedores_activos_asociados(self):
        respuesta = self.client.get(
            self.url, {"tipo": "ENTRADA", "medicamento": self.paracetamol.pk}
        )

        self.assertTemplateUsed(respuesta, "movimientos/movimiento_form.html")
        form = respuesta.context["form"]
        self.assertEqual(list(form.fields["proveedor"].queryset), [self.activo])
        self.assertEqual(form.initial["proveedor"], self.activo.pk)

    def test_salida_no_muestra_el_campo_proveedor(self):
        respuesta = self.client.get(
            self.url, {"tipo": "SALIDA", "medicamento": self.paracetamol.pk}
        )

        self.assertNotIn("proveedor", respuesta.context["form"].fields)

    def test_medicamento_sin_proveedores_muestra_aviso(self):
        respuesta = self.client.get(
            self.url, {"tipo": "ENTRADA", "medicamento": self.sin_proveedores.pk}
        )

        self.assertTrue(respuesta.context["form"].sin_proveedores)
        self.assertContains(respuesta, "no tiene proveedores activos asociados")

    def test_backend_rechaza_proveedor_no_asociado(self):
        respuesta = self.client.post(self.url, {
            "tipo": "ENTRADA",
            "medicamento": self.paracetamol.pk,
            "proveedor": self.no_asociado.pk,
            "cantidad": 10,
        })

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("proveedor", respuesta.context["form"].errors)
        self.paracetamol.refresh_from_db()
        self.assertEqual(self.paracetamol.stock, 10)
        self.assertEqual(MovimientoStock.objects.count(), 0)

    def test_entrada_valida_desde_la_pantalla(self):
        respuesta = self.client.post(self.url, {
            "tipo": "ENTRADA",
            "medicamento": self.paracetamol.pk,
            "proveedor": self.activo.pk,
            "cantidad": 10,
        })

        movimiento = MovimientoStock.objects.get()
        self.assertRedirects(respuesta, reverse("movimientos:detalle", args=[movimiento.pk]))
        self.paracetamol.refresh_from_db()
        self.assertEqual(self.paracetamol.stock, 20)

    def test_listado_tiene_boton_volver_al_inicio(self):
        respuesta = self.client.get(reverse("movimientos:lista"))

        self.assertContains(respuesta, f'href="{reverse("inicio")}"')
        self.assertContains(respuesta, "Volver al inicio")