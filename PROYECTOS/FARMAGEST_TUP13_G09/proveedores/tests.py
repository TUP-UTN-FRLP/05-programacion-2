from django.test import TestCase
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.contrib.messages import get_messages

from medicamentos.models import Medicamento

from .models import Proveedor
from .forms import ProveedorForm


class ProveedorTests(TestCase):

    def datos_proveedor(self):
        return {
            "razon_social": "Drogueria de Prueba S.R.L.",
            "nombre_fantasia": "Droguería Central",
            "cuit": "30000000015",
            "telefono": "2215551234",
            "email": "prueba@correo.com",
            "direccion": "Calle 50 N 123",
            "activo": True,
        }

    # 1. CUIT valido
    def test_cuit_valido(self):
        proveedor = Proveedor(**self.datos_proveedor())
        proveedor.full_clean()
        proveedor.save()

        self.assertEqual(Proveedor.objects.count(), 1)
        self.assertEqual(proveedor.cuit, "30000000015")
        self.assertTrue(proveedor.activo)

    # 2. CUIT invalido
    def test_cuit_invalido(self):
        cuit_invalidos = ["12345", "20ABC000003", "30000000016"]

        for cuit in cuit_invalidos:
            with self.subTest(cuit=cuit):
                datos = self.datos_proveedor()
                datos["cuit"] = cuit

                proveedor = Proveedor(**datos)

                with self.assertRaises(ValidationError) as error:
                    proveedor.full_clean()

                self.assertIn("cuit", error.exception.message_dict)
                self.assertEqual(Proveedor.objects.count(), 0)

    # 3. CUIT duplicado
    def test_cuit_duplicado(self):
        datos = self.datos_proveedor()
        proveedor = Proveedor.objects.create(**datos)

        datos_duplicados = datos.copy()
        datos_duplicados["razon_social"] = "Otra Drogueria"

        form = ProveedorForm(data=datos_duplicados)

        self.assertFalse(form.is_valid())
        self.assertIn("cuit", form.errors)
        self.assertEqual(Proveedor.objects.count(), 1)

        datos["telefono"] = "2214445566"
        form_edicion = ProveedorForm(
            data=datos,
            instance=proveedor
        )

        self.assertTrue(form_edicion.is_valid())

    # 4. Razon social obligatoria
    def test_razon_social_obligatoria(self):
        datos = self.datos_proveedor()
        datos["razon_social"] = ""

        form = ProveedorForm(data=datos)

        self.assertFalse(form.is_valid())
        self.assertIn("razon_social", form.errors)

        datos["razon_social"] = "   "
        form = ProveedorForm(data=datos)

        self.assertFalse(form.is_valid())
        self.assertIn("razon_social", form.errors)
        self.assertEqual(Proveedor.objects.count(), 0)

    # 5. Alta de proveedor
    def test_crear_proveedor(self):
        respuesta = self.client.post(
            reverse("proveedores:crear"),
            self.datos_proveedor(),
            follow=True
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(
            respuesta.redirect_chain[0][0],
            reverse("proveedores:lista")
        )

        self.assertEqual(Proveedor.objects.count(), 1)

        proveedor = Proveedor.objects.first()

        self.assertEqual(
            proveedor.razon_social,
            "Drogueria de Prueba S.R.L."
        )
        self.assertEqual(
            proveedor.nombre_fantasia,
            "Droguería Central"
        )
        self.assertEqual(str(proveedor), "Droguería Central")

        mensajes = list(get_messages(respuesta.wsgi_request))
        self.assertTrue(
            any("registrado correctamente" in str(m)
                for m in mensajes)
        )

    # 6. Edicion de proveedor
    def test_editar_proveedor(self):
        proveedor = Proveedor.objects.create(
            **self.datos_proveedor()
        )

        datos = self.datos_proveedor()
        datos["razon_social"] = "Drogueria Actualizada S.R.L."
        datos["nombre_fantasia"] = "Droguería Nueva"
        datos["telefono"] = "2219998888"

        respuesta = self.client.post(
            reverse("proveedores:editar", args=[proveedor.pk]),
            datos
        )

        self.assertRedirects(
            respuesta,
            reverse("proveedores:lista")
        )

        proveedor.refresh_from_db()

        self.assertEqual(
            proveedor.razon_social,
            "Drogueria Actualizada S.R.L."
        )
        self.assertEqual(
            proveedor.nombre_fantasia,
            "Droguería Nueva"
        )
        self.assertEqual(proveedor.telefono, "2219998888")
        self.assertEqual(proveedor.cuit, "30000000015")
        self.assertEqual(Proveedor.objects.count(), 1)

    # 7. Baja logica
    def test_baja_logica_proveedor(self):
        proveedor = Proveedor.objects.create(
            **self.datos_proveedor()
        )
        pk_original = proveedor.pk

        url = reverse(
            "proveedores:dar_de_baja",
            args=[proveedor.pk]
        )

        respuesta = self.client.get(url)
        self.assertEqual(respuesta.status_code, 200)

        proveedor.refresh_from_db()
        self.assertTrue(proveedor.activo)

        respuesta = self.client.post(url)

        self.assertRedirects(
            respuesta,
            reverse("proveedores:lista")
        )

        proveedor.refresh_from_db()

        self.assertFalse(proveedor.activo)
        self.assertEqual(Proveedor.objects.count(), 1)
        self.assertEqual(proveedor.pk, pk_original)

    # 8. Detalle de proveedor
    def test_detalle_proveedor(self):
        proveedor = Proveedor.objects.create(
            **self.datos_proveedor()
        )

        respuesta = self.client.get(
            reverse("proveedores:detalle", args=[proveedor.pk])
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(
            respuesta,
            "proveedores/detalle.html"
        )
        self.assertContains(respuesta, proveedor.razon_social)
        self.assertContains(respuesta, proveedor.cuit)
        self.assertContains(respuesta, proveedor.nombre_fantasia)

    # 8b. Detalle con medicamentos asociados y stock total
    def test_detalle_muestra_medicamentos_y_stock_total(self):
        proveedor = Proveedor.objects.create(
            **self.datos_proveedor()
        )
        otro = Proveedor.objects.create(
            razon_social="Proveedor Ajeno S.A.",
            cuit="30000000023",
        )

        amoxicilina = Medicamento.objects.create(
            nombre="Amoxicilina 500 mg",
            laboratorio="Roemmers",
            stock=4,
            stock_minimo=5,
        )
        paracetamol = Medicamento.objects.create(
            nombre="Paracetamol 500 mg",
            laboratorio="Bayer",
            stock=6,
            stock_minimo=2,
        )
        ajeno = Medicamento.objects.create(
            nombre="Loratadina 10 mg",
            laboratorio="Bago",
            stock=50,
            stock_minimo=5,
        )

        amoxicilina.proveedores.add(proveedor)
        paracetamol.proveedores.add(proveedor)
        ajeno.proveedores.add(otro)

        respuesta = self.client.get(
            reverse("proveedores:detalle", args=[proveedor.pk])
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Amoxicilina 500 mg")
        self.assertContains(respuesta, "Paracetamol 500 mg")
        self.assertNotContains(respuesta, "Loratadina 10 mg")
        self.assertEqual(respuesta.context["stock_total"], 10)
        self.assertContains(respuesta, "10 unidades")

    # 8c. Detalle sin medicamentos asociados
    def test_detalle_sin_medicamentos(self):
        proveedor = Proveedor.objects.create(
            **self.datos_proveedor()
        )

        respuesta = self.client.get(
            reverse("proveedores:detalle", args=[proveedor.pk])
        )

        self.assertEqual(respuesta.context["stock_total"], 0)
        self.assertContains(
            respuesta,
            "todavía no tiene medicamentos asociados"
        )

    # 9. __str__ devuelve nombre de fantasia
    def test_str_devuelve_nombre_fantasia(self):
        proveedor = Proveedor.objects.create(
            **self.datos_proveedor()
        )

        self.assertEqual(str(proveedor), "Droguería Central")

    # 10. __str__ devuelve razon social si no hay nombre de fantasia
    def test_str_devuelve_razon_social_si_no_hay_nombre_fantasia(self):
        datos = self.datos_proveedor()
        datos["nombre_fantasia"] = ""

        proveedor = Proveedor.objects.create(**datos)

        self.assertEqual(str(proveedor), proveedor.razon_social)