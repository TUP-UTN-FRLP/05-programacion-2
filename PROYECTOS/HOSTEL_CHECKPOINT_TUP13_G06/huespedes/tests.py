from django.contrib.auth.models import User
from django.contrib.messages import get_messages
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .mensajes import leer_persona, leer_respuesta
from .models import Huesped


def crear_huesped(**kwargs):
    """Atajo para armar un huésped válido; cada test pisa lo que necesita."""
    datos = {
        "nombre": "Lucía Pérez",
        "documento": "AB123456",
        "pais": "Argentina",
        "email": "lucia@example.com",
    }
    datos.update(kwargs)
    return Huesped.objects.create(**datos)


class HuespedModeloTest(TestCase):
    """Validaciones del modelo: RV-01, RV-02, RV-03 y baja lógica (D-05)."""

    def setUp(self):
        self.huesped = Huesped(
            nombre="Lucía Pérez", documento="AB123456", pais="Argentina"
        )

    def test_documento_de_5_caracteres_es_invalido_y_de_6_es_valido(self):
        self.huesped.documento = "12345"
        with self.assertRaises(ValidationError) as ctx:
            self.huesped.full_clean()
        self.assertIn("documento", ctx.exception.message_dict)
        self.huesped.documento = "123456"
        self.huesped.full_clean()

    def test_huesped_valido_pasa_full_clean(self):
        self.huesped.full_clean()  # no debe lanzar nada

    def test_documento_con_simbolos_es_invalido(self):
        self.huesped.documento = "12.345.678"

        with self.assertRaises(ValidationError) as ctx:
            self.huesped.full_clean()

        self.assertIn("documento", ctx.exception.message_dict)

    def test_documento_se_guarda_en_mayusculas(self):
        self.huesped.documento = "ab123456"

        self.huesped.full_clean()
        self.huesped.save()

        self.huesped.refresh_from_db()
        self.assertEqual(self.huesped.documento, "AB123456")

    def test_documento_repetido_es_invalido(self):
        crear_huesped(documento="AB123456")
        repetido = Huesped(nombre="Otra Persona", documento="ab123456", pais="Chile")

        with self.assertRaises(ValidationError) as ctx:
            repetido.full_clean()

        self.assertIn("documento", ctx.exception.message_dict)
        self.assertEqual(Huesped.objects.count(), 1)

    def test_nombre_solo_con_espacios_es_invalido(self):
        self.huesped.nombre = "     "

        with self.assertRaises(ValidationError) as ctx:
            self.huesped.full_clean()

        self.assertIn("nombre", ctx.exception.message_dict)

    def test_documento_de_6_caracteres_es_valido(self):
        self.huesped.documento = "AB1234"
        self.huesped.full_clean()

    def test_documento_de_15_caracteres_es_valido(self):
        self.huesped.documento = "A" * 15
        self.huesped.full_clean()

    def test_documento_de_16_caracteres_es_invalido(self):
        self.huesped.documento = "A" * 16

        with self.assertRaises(ValidationError) as ctx:
            self.huesped.full_clean()

        self.assertIn("documento", ctx.exception.message_dict)

    def test_pais_vacio_es_invalido(self):
        self.huesped.pais = ""

        with self.assertRaises(ValidationError) as ctx:
            self.huesped.full_clean()

        self.assertIn("pais", ctx.exception.message_dict)

    def test_dar_de_baja_y_reactivar_cambian_activo(self):
        huesped = crear_huesped()
        self.assertTrue(huesped.activo)

        huesped.dar_de_baja()
        huesped.refresh_from_db()
        self.assertFalse(huesped.activo)

        huesped.reactivar()
        huesped.refresh_from_db()
        self.assertTrue(huesped.activo)


class HuespedVistasTest(TestCase):
    """CRUD del huésped con el personal logueado."""

    def setUp(self):
        self.usuario = User.objects.create_user(username="personal", password="clave-segura-123")
        self.client.login(username="personal", password="clave-segura-123")
        self.huesped = crear_huesped()
        self.datos_validos = {
            "nombre": "Mateo Silva",
            "documento": "XY987654",
            "pais": "Uruguay",
            "email": "mateo@example.com",
        }

    def test_alta_con_next_vuelve_a_esa_pagina_con_el_huesped_elegido(self):
        """D-62: desde "Nueva reserva" se carga el huésped y se vuelve con ?huesped=<pk>."""
        url = reverse("huespedes:crear_huesped") + "?next=/reservas/nueva/%3Fhabitacion%3D3"
        respuesta = self.client.post(url, self.datos_validos)
        nuevo = Huesped.objects.get(documento="XY987654")
        self.assertRedirects(respuesta, f"/reservas/nueva/?habitacion=3&huesped={nuevo.pk}",
                             fetch_redirect_response=False)

    def test_listado_muestra_solo_activos_por_defecto(self):
        crear_huesped(nombre="Baja Persona", documento="BAJA1234", activo=False)

        respuesta = self.client.get(reverse("huespedes:listar_huespedes"))

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Lucía Pérez")
        self.assertNotContains(respuesta, "Baja Persona")

    def test_busqueda_por_documento_filtra(self):
        crear_huesped(nombre="Mateo Silva", documento="XY987654")

        respuesta = self.client.get(
            reverse("huespedes:listar_huespedes"), {"q": "XY9876"}
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Mateo Silva")
        self.assertNotContains(respuesta, "Lucía Pérez")

    def test_crear_huesped_valido_redirige_al_detalle(self):
        respuesta = self.client.post(
            reverse("huespedes:crear_huesped"), self.datos_validos
        )

        nuevo = Huesped.objects.get(documento="XY987654")
        self.assertRedirects(
            respuesta, reverse("huespedes:detalle_huesped", args=[nuevo.pk])
        )
        mensajes = [str(m) for m in get_messages(respuesta.wsgi_request)]
        self.assertIn("Se registró a Mateo Silva.", mensajes)

    def test_crear_huesped_invalido_no_guarda_y_muestra_error(self):
        self.datos_validos["documento"] = "12"

        respuesta = self.client.post(
            reverse("huespedes:crear_huesped"), self.datos_validos
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.context["form"].errors.get("documento"))
        self.assertEqual(Huesped.objects.count(), 1)

    def test_editar_huesped_guarda_cambios(self):
        datos = {
            "nombre": "Lucía Pérez Gómez",
            "documento": "AB123456",
            "pais": "Chile",
            "email": "lucia@example.com",
        }

        respuesta = self.client.post(
            reverse("huespedes:editar_huesped", args=[self.huesped.pk]), datos
        )

        self.assertRedirects(
            respuesta, reverse("huespedes:detalle_huesped", args=[self.huesped.pk])
        )
        self.huesped.refresh_from_db()
        self.assertEqual(self.huesped.pais, "Chile")
        self.assertEqual(self.huesped.nombre, "Lucía Pérez Gómez")

    def test_baja_por_get_muestra_confirmacion_sin_cambiar(self):
        respuesta = self.client.get(
            reverse("huespedes:dar_de_baja_huesped", args=[self.huesped.pk])
        )

        self.assertEqual(respuesta.status_code, 200)
        self.huesped.refresh_from_db()
        self.assertTrue(self.huesped.activo)

    def test_baja_por_post_desactiva(self):
        respuesta = self.client.post(
            reverse("huespedes:dar_de_baja_huesped", args=[self.huesped.pk])
        )

        self.assertRedirects(
            respuesta, reverse("huespedes:detalle_huesped", args=[self.huesped.pk])
        )
        self.huesped.refresh_from_db()
        self.assertFalse(self.huesped.activo)

    def test_reactivar_por_get_no_esta_permitido(self):
        self.huesped.dar_de_baja()
        respuesta = self.client.get(reverse("huespedes:reactivar_huesped", args=[self.huesped.pk]))
        self.assertEqual(respuesta.status_code, 405)
        self.huesped.refresh_from_db()
        self.assertFalse(self.huesped.activo)

    def test_reactivar_por_post_activa(self):
        self.huesped.dar_de_baja()

        respuesta = self.client.post(
            reverse("huespedes:reactivar_huesped", args=[self.huesped.pk])
        )

        self.assertRedirects(
            respuesta, reverse("huespedes:detalle_huesped", args=[self.huesped.pk])
        )
        self.huesped.refresh_from_db()
        self.assertTrue(self.huesped.activo)


class HuespedAdminTest(TestCase):
    """Admin de huéspedes (RF-09): listado, sin borrado y acción de baja."""

    def setUp(self):
        User.objects.create_superuser("admin", "admin@example.com", "clave-segura-123")
        self.client.login(username="admin", password="clave-segura-123")
        self.huesped = crear_huesped()

    def test_admin_lista_huespedes_para_superusuario(self):
        respuesta = self.client.get(reverse("admin:huespedes_huesped_changelist"))

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "AB123456")

    def test_admin_no_permite_borrar_huespedes(self):
        respuesta = self.client.get(
            reverse("admin:huespedes_huesped_delete", args=[self.huesped.pk])
        )

        self.assertEqual(respuesta.status_code, 403)


class HuespedLoginTest(TestCase):
    """La gestión de huéspedes exige login (RF-08)."""

    def test_listado_sin_login_redirige_al_login(self):
        url = reverse("huespedes:listar_huespedes")

        respuesta = self.client.get(url)

        self.assertRedirects(respuesta, f"{reverse('login')}?next={url}")

    def test_alta_sin_login_redirige_al_login(self):
        url = reverse("huespedes:crear_huesped")

        respuesta = self.client.post(
            url, {"nombre": "Ana Ruiz", "documento": "ZZ123456", "pais": "Perú"}
        )

        self.assertRedirects(respuesta, f"{reverse('login')}?next={url}")
        self.assertEqual(Huesped.objects.count(), 0)


class HuespedTelefonoTest(TestCase):
    """D-67: el teléfono argentino se guarda como +549 y el que no se entiende se rechaza."""

    def _con_telefono(self, telefono):
        huesped = Huesped(nombre="Rocío Navarro", telefono=telefono)
        huesped.full_clean()
        return huesped.telefono

    def test_telefono_con_mas_y_espacios_se_normaliza(self):
        """BUG-V2-01: max_length=16 se valida antes de clean(), así que el formato con espacios falla."""
        self.assertEqual(self._con_telefono("+54 9 294 412 3456"), "+5492944123456")

    def test_telefono_argentino_en_varios_formatos_se_normaliza(self):
        formatos = [
            "2944123456",
            "294 412-3456",
            "0294 4123456",
            "0294 15 4123456",
            "+5492944123456",
            "54 294 4123456",
            "005492944123456",
        ]
        for formato in formatos:
            with self.subTest(formato=formato):
                self.assertEqual(self._con_telefono(formato), "+5492944123456")

    def test_telefono_de_otro_pais_con_mas_se_conserva(self):
        self.assertEqual(self._con_telefono("+56 9 5555 0104"), "+56955550104")

    def test_telefono_que_no_se_entiende_es_invalido(self):
        for texto in ("12345", "abcdef", "29441234567890123"):
            with self.subTest(texto=texto):
                huesped = Huesped(nombre="Rocío Navarro", telefono=texto)
                with self.assertRaises(ValidationError) as ctx:
                    huesped.full_clean()
                self.assertIn("telefono", ctx.exception.message_dict)

    def test_telefono_para_mostrar_usa_el_formato_legible(self):
        huesped = Huesped(nombre="Rocío", telefono="+5492944123456")
        self.assertEqual(huesped.telefono_para_mostrar, "+54 9 294 412-3456")


class HuespedSinDocumentoTest(TestCase):
    """D-67: sin teléfono, documento y país son obligatorios; con teléfono se completan después."""

    def test_alta_solo_con_nombre_y_telefono_es_valida(self):
        huesped = Huesped(nombre="Rocío Navarro", telefono="294 412 3456")
        huesped.full_clean()
        huesped.save()
        huesped.refresh_from_db()
        self.assertIsNone(huesped.documento)
        self.assertEqual(huesped.pais, "")
        self.assertEqual(huesped.telefono, "+5492944123456")

    def test_sin_telefono_ni_documento_es_invalido(self):
        huesped = Huesped(nombre="Rocío Navarro", pais="Argentina")
        with self.assertRaises(ValidationError) as ctx:
            huesped.full_clean()
        self.assertIn("documento", ctx.exception.message_dict)

    def test_sin_telefono_ni_pais_es_invalido(self):
        huesped = Huesped(nombre="Rocío Navarro", documento="AB123456")
        with self.assertRaises(ValidationError) as ctx:
            huesped.full_clean()
        self.assertIn("pais", ctx.exception.message_dict)

    def test_dos_huespedes_sin_documento_son_validos(self):
        for nombre, telefono in (("Rocío Navarro", "2944550109"), ("Ignacio Villalba", "2944550110")):
            huesped = Huesped(nombre=nombre, telefono=telefono)
            huesped.full_clean()
            huesped.save()
        self.assertEqual(Huesped.objects.filter(documento__isnull=True).count(), 2)

    def test_datos_incompletos_es_verdadero_si_falta_documento_o_pais(self):
        self.assertTrue(Huesped(nombre="A", telefono="+5492944550109").datos_incompletos)
        self.assertTrue(Huesped(nombre="A", documento="AB123456", pais="").datos_incompletos)
        self.assertTrue(Huesped(nombre="A", documento=None, pais="Chile").datos_incompletos)


class HuespedAlergiasTest(TestCase):
    """D-67: alergias de hasta 30 letras, obligatorias si está la marca."""

    def _nuevo(self, **cambios):
        datos = {"nombre": "Anna Schmidt", "documento": "DE345678", "pais": "Alemania"}
        datos.update(cambios)
        return Huesped(**datos)

    def test_alergia_de_30_letras_es_valida(self):
        self._nuevo(tiene_alergias=True, alergias="a" * 30).full_clean()

    def test_alergia_de_31_letras_es_invalida(self):
        huesped = self._nuevo(tiene_alergias=True, alergias="a" * 31)
        with self.assertRaises(ValidationError) as ctx:
            huesped.full_clean()
        self.assertIn("alergias", ctx.exception.message_dict)

    def test_marca_sin_texto_es_invalida(self):
        for texto in ("", "   "):
            with self.subTest(texto=texto):
                huesped = self._nuevo(tiene_alergias=True, alergias=texto)
                with self.assertRaises(ValidationError) as ctx:
                    huesped.full_clean()
                self.assertIn("alergias", ctx.exception.message_dict)

    def test_marca_con_texto_es_valida(self):
        huesped = self._nuevo(tiene_alergias=True, alergias="Celíaca")
        huesped.full_clean()
        self.assertEqual(huesped.alergias, "Celíaca")

    def test_sin_marca_el_texto_se_vacia(self):
        huesped = self._nuevo(tiene_alergias=False, alergias="Maní")
        huesped.full_clean()
        self.assertEqual(huesped.alergias, "")


class HuespedPorTelefonoTest(TestCase):
    """D-67: por_telefono reutiliza, crea y no confunde a dos personas con el mismo teléfono."""

    def test_reutiliza_al_huesped_con_mismo_telefono_y_nombre(self):
        existente = Huesped.por_telefono("Rocío Navarro", "294 412 3456")
        otra_vez = Huesped.por_telefono("rocío  NAVARRO", "+5492944123456")
        self.assertEqual(existente.pk, otra_vez.pk)
        self.assertEqual(Huesped.objects.count(), 1)

    def test_crea_un_huesped_nuevo_si_no_existe(self):
        huesped = Huesped.por_telefono("Rocío Navarro", "2944123456")
        self.assertIsNotNone(huesped.pk)
        self.assertEqual(huesped.telefono, "+5492944123456")
        self.assertIsNone(huesped.documento)

    def test_no_confunde_a_dos_personas_que_comparten_telefono(self):
        madre = Huesped.por_telefono("Laura Pérez", "2944123456")
        hijo = Huesped.por_telefono("Tomás Pérez", "2944123456")
        self.assertNotEqual(madre.pk, hijo.pk)
        self.assertEqual(Huesped.objects.count(), 2)

    def test_telefono_que_no_se_entiende_lanza_error(self):
        with self.assertRaises(ValidationError):
            Huesped.por_telefono("Rocío Navarro", "123")
        self.assertEqual(Huesped.objects.count(), 0)

class LeerRespuestaTest(TestCase):
    """D-117: lo que el huésped contesta por WhatsApp se entiende aunque venga desprolijo."""

    def test_lee_la_respuesta_completa(self):
        datos = leer_respuesta(
            "Hola! te paso los datos\n"
            "Nombre y apellido: Ana Ruiz\nDNI o pasaporte: 30.123.456\nPaís: Argentina\n"
            "WhatsApp: 294 412 3456\nAlergias: celíaca\nAcompañantes:\n1) Luis Paz 32111222\n2) Eva Sosa"
        )
        self.assertEqual(datos["nombre"], "Ana Ruiz")
        self.assertEqual(datos["documento"], "30123456")
        self.assertEqual(datos["pais"], "Argentina")
        self.assertEqual(datos["telefono"], "294 412 3456")
        self.assertEqual(datos["alergias"], "celíaca")
        self.assertEqual(datos["personas"], [
            {"nombre": "Luis Paz", "documento": "32111222"}, {"nombre": "Eva Sosa", "documento": ""},
        ])
        self.assertEqual(datos["sin_leer"], [])

    def test_lee_una_lista_de_nombres_sola(self):
        datos = leer_respuesta("ana ruiz 30.123.456\nLUIS PAZ - DNI 32111222\nSosa, Eva")
        self.assertEqual(datos["nombre"], "")
        self.assertEqual([p["nombre"] for p in datos["personas"]], ["Ana Ruiz", "Luis Paz", "Sosa Eva"])
        self.assertEqual([p["documento"] for p in datos["personas"]], ["30123456", "32111222", ""])

    def test_el_dato_puede_venir_en_el_renglon_de_abajo(self):
        datos = leer_respuesta("Nombre y apellido:\nAna Ruiz\nDNI:\n30123456")
        self.assertEqual((datos["nombre"], datos["documento"]), ("Ana Ruiz", "30123456"))

    def test_no_y_ninguna_quedan_vacios(self):
        datos = leer_respuesta("Nombre: Ana Ruiz\nAlergias: ninguna\nAcompañantes: no")
        self.assertEqual(datos["alergias"], "")
        self.assertEqual(datos["personas"], [])
        self.assertEqual(datos["sin_leer"], [])

    def test_saca_la_marca_que_pone_whatsapp_al_copiar(self):
        datos = leer_respuesta("[10:32, 17/12/2026] Ana: Luis Paz 32111222")
        self.assertEqual(datos["personas"], [{"nombre": "Luis Paz", "documento": "32111222"}])

    def test_lo_que_no_se_entiende_vuelve_aparte(self):
        datos = leer_respuesta("Ana Ruiz 30123456\nPedro")
        self.assertEqual(len(datos["personas"]), 1)
        self.assertEqual(datos["sin_leer"], ["Pedro"])

    def test_texto_vacio_no_devuelve_nadie(self):
        self.assertEqual(leer_respuesta("")["personas"], [])

    def test_una_persona_sin_apellido_no_vale(self):
        self.assertEqual(leer_persona("Pedro 30123456"), ("", "30123456"))
        self.assertEqual(leer_persona("3. maría josé del valle DNI 30.123.456"), ("María José Del Valle", "30123456"))


class PorDocumentoTest(TestCase):
    """D-117 y D-118: por_telefono también reconoce por documento y reactiva a quien vuelve."""

    def test_reactiva_al_huesped_dado_de_baja_que_vuelve(self):
        baja = Huesped.por_telefono("Rocío Navarro", "2944123456")
        baja.dar_de_baja()
        vuelve = Huesped.por_telefono("Rocío Navarro", "2944123456")
        self.assertEqual(baja.pk, vuelve.pk)
        self.assertTrue(Huesped.objects.get(pk=baja.pk).activo)

    def test_con_el_mismo_documento_es_la_misma_persona_aunque_cambie_el_telefono(self):
        ana = Huesped.por_telefono("Ana Ruiz", "2944123456", "30123456", "Argentina")
        otra_vez = Huesped.por_telefono("Ana María Ruiz", "2944999888", "30.123.456")
        self.assertEqual(ana.pk, otra_vez.pk)
        self.assertEqual(otra_vez.telefono, "+5492944999888")

    def test_un_documento_cargado_a_nombre_de_otro_es_un_error(self):
        Huesped.por_telefono("Ana Ruiz", "2944123456", "30123456")
        with self.assertRaises(ValidationError):
            Huesped.por_telefono("Pedro Gómez", "2944555666", "30123456")
        self.assertEqual(Huesped.objects.count(), 1)

    def test_completa_lo_que_faltaba_sin_pisar_lo_cargado(self):
        Huesped.por_telefono("Ana Ruiz", "2944123456", pais="Argentina")
        ana = Huesped.por_telefono("Ana Ruiz", "2944123456", "30123456", "Chile")
        self.assertEqual((ana.documento, ana.pais), ("30123456", "Argentina"))


class HuespedTelefonoVistasTest(TestCase):
    """Alta por formulario sin documento y búsqueda por teléfono (D-67)."""

    def setUp(self):
        User.objects.create_user(username="personal", password="clave-segura-123")
        self.client.login(username="personal", password="clave-segura-123")

    def test_formulario_completo_exige_documento_y_pais(self):
        respuesta = self.client.post(
            reverse("huespedes:crear_huesped"), {"nombre": "Rocío Navarro", "telefono": "2944550109"}
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("documento", respuesta.context["form"].errors)
        self.assertIn("pais", respuesta.context["form"].errors)
        self.assertEqual(Huesped.objects.count(), 0)

    def test_el_listado_dice_falta_cuando_no_hay_documento(self):
        Huesped.objects.create(nombre="Ignacio Villalba", telefono="+5492944550110")
        respuesta = self.client.get(reverse("huespedes:listar_huespedes"))
        self.assertContains(respuesta, '<td data-label="Documento">Falta</td>')
        self.assertNotContains(respuesta, "None")

    def test_busqueda_por_digitos_del_telefono_encuentra_al_huesped(self):
        crear_huesped(nombre="Rocío Navarro", documento="CD123456", telefono="+5492944550109")
        crear_huesped(nombre="Otro Huésped", documento="EF123456", telefono="+5491155550102")
        respuesta = self.client.get(reverse("huespedes:listar_huespedes"), {"q": "294 455-0109"})
        nombres = [h.nombre for h in respuesta.context["page_obj"]]
        self.assertEqual(nombres, ["Rocío Navarro"])


class HuespedVueltaConNextTest(TestCase):
    """D-93: al completar los datos para la llegada se vuelve a la ficha; un ?next= externo se ignora."""

    def setUp(self):
        User.objects.create_user(username="personal", password="clave-segura-123")
        self.client.login(username="personal", password="clave-segura-123")
        self.huesped = crear_huesped()
        self.url = reverse("huespedes:editar_huesped", args=[self.huesped.pk])
        self.datos = {"nombre": "Lucía Pérez", "documento": "AB123456", "pais": "Chile", "email": "lucia@example.com"}
        self.ficha = reverse("huespedes:detalle_huesped", args=[self.huesped.pk])

    def test_con_next_interno_vuelve_a_esa_pagina_al_guardar(self):
        destino = "/reservas/5/"
        respuesta = self.client.post(f"{self.url}?next={destino}", self.datos)
        self.assertRedirects(respuesta, destino, fetch_redirect_response=False)
        self.huesped.refresh_from_db()
        self.assertEqual(self.huesped.pais, "Chile")

    def test_con_next_externo_se_ignora_y_vuelve_a_la_ficha(self):
        for externo in ("https://sitio-malo.example/robo", "//sitio-malo.example/robo", "javascript:alert(1)"):
            with self.subTest(next=externo):
                respuesta = self.client.post(f"{self.url}?next={externo}", self.datos)
                self.assertRedirects(respuesta, self.ficha)


class BuscarHuespedTest(TestCase):
    """D-110: buscar a quien ya se alojó, escribiendo una parte del nombre, el teléfono o el documento."""

    def setUp(self):
        self.ana = Huesped.objects.create(nombre="Ana Pérez", documento="30111222", pais="Argentina",
                                          telefono="+5492944123456")
        self.mariana = Huesped.objects.create(nombre="Mariana Gómez", documento="AB998877", pais="Chile")
        Huesped.objects.create(nombre="Ana Baja", documento="30999888", pais="Argentina", activo=False)

    def test_no_importan_acentos_mayusculas_ni_el_orden(self):
        for texto in ("pérez", "PEREZ", "perez ana", "  ana   per "):
            with self.subTest(texto=texto):
                self.assertEqual(Huesped.buscar(texto), [self.ana])

    def test_una_parte_puede_coincidir_con_varios_y_los_de_baja_no_salen(self):
        self.assertCountEqual(Huesped.buscar("ana"), [self.ana, self.mariana])

    def test_por_telefono_con_guiones_o_por_documento(self):
        self.assertEqual(Huesped.buscar("294 412-3456"), [self.ana])
        self.assertEqual(Huesped.buscar("30111222"), [self.ana])
        self.assertEqual(Huesped.buscar("ab998877"), [self.mariana])

    def test_la_opcion_de_la_lista_encuentra_solo_a_esa_persona(self):
        for huesped in (self.ana, self.mariana):  # una con teléfono, la otra con documento
            self.assertEqual(Huesped.buscar(huesped.para_elegir), [huesped])

    def test_sin_texto_o_sin_coincidencias_no_devuelve_a_nadie(self):
        for texto in ("", "   ", None, "Zzz"):
            with self.subTest(texto=texto):
                self.assertEqual(Huesped.buscar(texto), [])
