"""Tests de la app reservas (contrato de ARQUITECTURA.md sección 11).

Escritos antes que la implementación (TDD, como el BANCO): quedan en rojo hasta que
T2 implemente modelos, servicios, forms y vistas. Las fechas son siempre relativas a hoy.
"""
from datetime import timedelta
from io import StringIO
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from habitaciones.models import Comodidad, Habitacion
from huespedes.models import Huesped

from . import servicios
from .models import Reserva


def crear_huesped(documento="AB123456", nombre="Lucía Pérez", pais="Argentina", **extra):
    return Huesped.objects.create(nombre=nombre, documento=documento, pais=pais, **extra)


def crear_habitacion(numero=3, camas=4, precio="1000.00", **extra):
    return Habitacion.objects.create(numero=numero, camas=camas, precio_noche=Decimal(precio), **extra)


def crear_reserva_directa(huesped, habitacion, ingreso, egreso, personas=1,
                          estado=Reserva.CONFIRMADA):
    """Inserta una reserva sin pasar por el servicio (para armar escenarios, incluso pasados)."""
    noches = (egreso - ingreso).days
    return Reserva.objects.create(
        huesped=huesped, habitacion=habitacion, ingreso=ingreso, egreso=egreso,
        personas=personas, total=habitacion.precio_noche * noches, estado=estado,
    )


class ReservaModeloTest(TestCase):
    """RN-01, RV-07, RV-08, D-05 y métodos de dominio."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.huesped = crear_huesped()
        self.habitacion = crear_habitacion()

    def armar(self, **cambios):
        datos = dict(huesped=self.huesped, habitacion=self.habitacion,
                     ingreso=self.hoy + timedelta(days=5),
                     egreso=self.hoy + timedelta(days=8), personas=2)
        datos.update(cambios)
        return Reserva(**datos)

    def test_reserva_valida_pasa_full_clean(self):
        self.armar().full_clean(exclude=["total"])

    def test_egreso_igual_al_ingreso_es_invalido(self):
        dia = self.hoy + timedelta(days=5)
        with self.assertRaises(ValidationError) as ctx:
            self.armar(ingreso=dia, egreso=dia).full_clean(exclude=["total"])
        self.assertIn("egreso", ctx.exception.message_dict)

    def test_egreso_anterior_al_ingreso_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self.armar(ingreso=self.hoy + timedelta(days=8),
                       egreso=self.hoy + timedelta(days=5)).full_clean(exclude=["total"])
        self.assertIn("egreso", ctx.exception.message_dict)

    def test_ingreso_hoy_es_valido(self):
        self.armar(ingreso=self.hoy, egreso=self.hoy + timedelta(days=2)).full_clean(exclude=["total"])

    def test_ingreso_en_el_pasado_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self.armar(ingreso=self.hoy - timedelta(days=1),
                       egreso=self.hoy + timedelta(days=2)).full_clean(exclude=["total"])
        self.assertIn("ingreso", ctx.exception.message_dict)

    def test_reserva_guardada_con_ingreso_pasado_sigue_siendo_valida(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion,
                                        self.hoy - timedelta(days=10), self.hoy - timedelta(days=7))
        reserva.full_clean()

    def test_cero_personas_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self.armar(personas=0).full_clean(exclude=["total"])
        self.assertIn("personas", ctx.exception.message_dict)

    def test_una_persona_es_valido(self):
        self.armar(personas=1).full_clean(exclude=["total"])

    def test_estadia_de_30_noches_es_valida(self):
        self.armar(ingreso=self.hoy + timedelta(days=5),
                   egreso=self.hoy + timedelta(days=35)).full_clean(exclude=["total"])

    def test_estadia_de_31_noches_es_invalida(self):
        with self.assertRaises(ValidationError) as ctx:
            self.armar(ingreso=self.hoy + timedelta(days=5),
                       egreso=self.hoy + timedelta(days=36)).full_clean(exclude=["total"])
        self.assertIn("egreso", ctx.exception.message_dict)

    def test_ingreso_a_365_dias_es_valido(self):
        ingreso = self.hoy + timedelta(days=365)
        self.armar(ingreso=ingreso, egreso=ingreso + timedelta(days=2)).full_clean(exclude=["total"])

    def test_ingreso_a_mas_de_un_anio_es_invalido(self):
        ingreso = self.hoy + timedelta(days=366)
        with self.assertRaises(ValidationError) as ctx:
            self.armar(ingreso=ingreso, egreso=ingreso + timedelta(days=2)).full_clean(exclude=["total"])
        self.assertIn("ingreso", ctx.exception.message_dict)

    def test_huesped_inactivo_no_puede_reservar(self):
        self.huesped.dar_de_baja()
        with self.assertRaises(ValidationError) as ctx:
            self.armar().full_clean(exclude=["total"])
        self.assertIn("huesped", ctx.exception.message_dict)

    def test_habitacion_inactiva_no_puede_reservarse(self):
        self.habitacion.dar_de_baja()
        with self.assertRaises(ValidationError) as ctx:
            self.armar().full_clean(exclude=["total"])
        self.assertIn("habitacion", ctx.exception.message_dict)

    def test_noches_es_la_diferencia_de_fechas(self):
        self.assertEqual(self.armar().noches, 3)

    def test_reserva_con_egreso_pasado_esta_finalizada(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion,
                                        self.hoy - timedelta(days=10), self.hoy - timedelta(days=7))
        self.assertEqual(reserva.etapa, "Finalizada")

    def test_reserva_futura_esta_proxima(self):
        self.assertEqual(self.armar().etapa, "Próxima")

    def test_reserva_en_curso(self):
        reserva = self.armar(ingreso=self.hoy - timedelta(days=1), egreso=self.hoy + timedelta(days=2))
        self.assertEqual(reserva.etapa, "En curso")

    def test_reserva_cancelada_tiene_etapa_cancelada(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion,
                                        self.hoy + timedelta(days=5), self.hoy + timedelta(days=8),
                                        estado=Reserva.CANCELADA)
        self.assertEqual(reserva.etapa, "Cancelada")

    def test_cancelar_cambia_el_estado(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion,
                                        self.hoy + timedelta(days=5), self.hoy + timedelta(days=8))
        self.assertTrue(reserva.puede_cancelarse)
        reserva.cancelar()
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.CANCELADA)
        self.assertEqual(Reserva.objects.count(), 1)  # no se borra: queda el historial

    def test_cancelar_dos_veces_lanza_error(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion,
                                        self.hoy + timedelta(days=5), self.hoy + timedelta(days=8))
        reserva.cancelar()
        self.assertFalse(reserva.puede_cancelarse)
        with self.assertRaises(ValidationError):
            reserva.cancelar()

    def test_no_se_puede_cancelar_una_reserva_terminada(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion,
                                        self.hoy - timedelta(days=10), self.hoy - timedelta(days=7))
        self.assertFalse(reserva.puede_cancelarse)
        with self.assertRaises(ValidationError):
            reserva.cancelar()
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)


class DisponibilidadTest(TestCase):
    """RN-02: sin solapamiento por habitación (solo cuentan las confirmadas)."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.huesped = crear_huesped()
        self.habitacion = crear_habitacion()
        self.ingreso = self.hoy + timedelta(days=10)
        self.egreso = self.hoy + timedelta(days=14)
        self.existente = crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)

    def test_fechas_libres_no_lanzan_error(self):
        servicios.validar_disponibilidad(self.habitacion, self.hoy + timedelta(days=20),
                                         self.hoy + timedelta(days=22))

    def test_fechas_solapadas_lanzan_error(self):
        with self.assertRaises(ValidationError) as ctx:
            servicios.validar_disponibilidad(self.habitacion, self.hoy + timedelta(days=12),
                                             self.hoy + timedelta(days=16))
        mensaje = " ".join(ctx.exception.messages)
        self.assertIn("ya está reservada", mensaje)
        self.assertIn(f"{self.ingreso:%d/%m/%Y}", mensaje)
        self.assertIn(f"{self.egreso:%d/%m/%Y}", mensaje)

    def test_reserva_contenida_dentro_de_otra_lanza_error(self):
        with self.assertRaises(ValidationError):
            servicios.validar_disponibilidad(self.habitacion, self.hoy + timedelta(days=11),
                                             self.hoy + timedelta(days=12))

    def test_reserva_que_empieza_el_dia_del_egreso_no_se_solapa(self):
        servicios.validar_disponibilidad(self.habitacion, self.egreso, self.egreso + timedelta(days=2))

    def test_reserva_que_termina_el_dia_del_ingreso_no_se_solapa(self):
        servicios.validar_disponibilidad(self.habitacion, self.ingreso - timedelta(days=2), self.ingreso)

    def test_reserva_cancelada_no_bloquea_fechas(self):
        self.existente.cancelar()
        servicios.validar_disponibilidad(self.habitacion, self.ingreso, self.egreso)

    def test_otra_habitacion_no_se_ve_afectada(self):
        otra = crear_habitacion(numero=4)
        servicios.validar_disponibilidad(otra, self.ingreso, self.egreso)


class CapacidadTest(TestCase):
    """RN-03: personas <= camas."""

    def setUp(self):
        self.habitacion = crear_habitacion(numero=3, camas=4)

    def test_personas_igual_a_camas_es_valido(self):
        servicios.validar_capacidad(self.habitacion, 4)

    def test_personas_menor_a_camas_es_valido(self):
        servicios.validar_capacidad(self.habitacion, 1)

    def test_personas_mayor_a_camas_lanza_error(self):
        with self.assertRaises(ValidationError) as ctx:
            servicios.validar_capacidad(self.habitacion, 6)
        mensaje = " ".join(ctx.exception.messages)
        self.assertIn("3", mensaje)
        self.assertIn("4 camas", mensaje)
        self.assertIn("6 personas", mensaje)


class TotalTest(TestCase):
    """RN-04: total = noches x precio por noche, guardado y congelado."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.huesped = crear_huesped()
        self.habitacion = crear_habitacion(precio="1500.50")

    def test_total_es_noches_por_precio(self):
        reserva = Reserva(huesped=self.huesped, habitacion=self.habitacion,
                          ingreso=self.hoy + timedelta(days=5), egreso=self.hoy + timedelta(days=8),
                          personas=2)
        total = servicios.calcular_total(reserva)
        self.assertIsInstance(total, Decimal)
        self.assertEqual(total, Decimal("4501.50"))

    def test_total_de_una_noche_es_el_precio(self):
        reserva = Reserva(huesped=self.huesped, habitacion=self.habitacion,
                          ingreso=self.hoy + timedelta(days=5), egreso=self.hoy + timedelta(days=6),
                          personas=1)
        self.assertEqual(servicios.calcular_total(reserva), Decimal("1500.50"))

    def test_total_con_precio_con_centavos(self):
        habitacion = crear_habitacion(numero=8, precio="12345.67")
        reserva = Reserva(huesped=self.huesped, habitacion=habitacion,
                          ingreso=self.hoy + timedelta(days=5), egreso=self.hoy + timedelta(days=8),
                          personas=1)
        self.assertEqual(servicios.calcular_total(reserva), Decimal("37037.01"))

    def test_total_no_cambia_si_despues_cambia_el_precio(self):
        reserva = servicios.crear_reserva(self.huesped, self.habitacion,
                                          self.hoy + timedelta(days=5), self.hoy + timedelta(days=7), 2)
        self.habitacion.precio_noche = Decimal("9999.00")
        self.habitacion.save()
        reserva.refresh_from_db()
        self.assertEqual(reserva.total, Decimal("3001.00"))


class CrearReservaTest(TestCase):
    """Servicio completo: RN-01 a RN-04 juntas."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.huesped = crear_huesped()
        self.habitacion = crear_habitacion(camas=4, precio="1000.00")

    def test_crear_reserva_valida_queda_confirmada_con_total(self):
        reserva = servicios.crear_reserva(self.huesped, self.habitacion,
                                          self.hoy + timedelta(days=5), self.hoy + timedelta(days=8), 3)
        self.assertIsNotNone(reserva.pk)
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)
        self.assertEqual(reserva.total, Decimal("3000.00"))
        self.assertEqual(Reserva.objects.count(), 1)

    def test_crear_reserva_con_egreso_invalido_no_guarda_nada(self):
        with self.assertRaises(ValidationError):
            servicios.crear_reserva(self.huesped, self.habitacion,
                                    self.hoy + timedelta(days=8), self.hoy + timedelta(days=5), 2)
        self.assertEqual(Reserva.objects.count(), 0)

    def test_crear_reserva_con_ingreso_pasado_no_guarda_nada(self):
        with self.assertRaises(ValidationError):
            servicios.crear_reserva(self.huesped, self.habitacion,
                                    self.hoy - timedelta(days=1), self.hoy + timedelta(days=2), 2)
        self.assertEqual(Reserva.objects.count(), 0)

    def test_crear_reserva_con_mas_personas_que_camas_no_guarda_nada(self):
        with self.assertRaises(ValidationError):
            servicios.crear_reserva(self.huesped, self.habitacion,
                                    self.hoy + timedelta(days=5), self.hoy + timedelta(days=8), 5)
        self.assertEqual(Reserva.objects.count(), 0)

    def test_crear_reserva_solapada_no_guarda_nada(self):
        servicios.crear_reserva(self.huesped, self.habitacion,
                                self.hoy + timedelta(days=5), self.hoy + timedelta(days=8), 2)
        with self.assertRaises(ValidationError):
            servicios.crear_reserva(self.huesped, self.habitacion,
                                    self.hoy + timedelta(days=7), self.hoy + timedelta(days=10), 2)
        self.assertEqual(Reserva.objects.count(), 1)

    def test_crear_reserva_para_huesped_inactivo_no_guarda_nada(self):
        self.huesped.dar_de_baja()
        with self.assertRaises(ValidationError):
            servicios.crear_reserva(self.huesped, self.habitacion,
                                    self.hoy + timedelta(days=5), self.hoy + timedelta(days=8), 2)
        self.assertEqual(Reserva.objects.count(), 0)


class ReservaVistasTest(TestCase):
    """Vistas con login: RF-03, RF-04, RF-13, RN-02, RN-03, D-24, D-39."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.usuario = User.objects.create_user("recepcion", password="clave-de-prueba-123")
        self.client.login(username="recepcion", password="clave-de-prueba-123")
        self.huesped = crear_huesped()
        self.habitacion = crear_habitacion(numero=3, camas=4, precio="1000.00")
        self.ingreso = self.hoy + timedelta(days=10)
        self.egreso = self.hoy + timedelta(days=13)

    def datos_alta(self, **cambios):
        datos = {"huesped": self.huesped.pk, "habitacion": self.habitacion.pk,
                 "ingreso": self.ingreso.isoformat(), "egreso": self.egreso.isoformat(),
                 "personas": 2}
        datos.update(cambios)
        return datos

    def mensajes(self, respuesta):
        return [str(m) for m in respuesta.context["messages"]]

    def test_alta_por_get_muestra_el_formulario(self):
        respuesta = self.client.get(reverse("reservas:crear_reserva"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("form", respuesta.context)

    def test_alta_por_get_precarga_huesped_y_habitacion(self):
        url = reverse("reservas:crear_reserva") + f"?huesped={self.huesped.pk}&habitacion={self.habitacion.pk}"
        respuesta = self.client.get(url)
        self.assertEqual(respuesta.context["form"].initial.get("huesped"), str(self.huesped.pk))
        self.assertEqual(respuesta.context["form"].initial.get("habitacion"), str(self.habitacion.pk))

    def test_alta_valida_redirige_al_detalle(self):
        respuesta = self.client.post(reverse("reservas:crear_reserva"), self.datos_alta())
        reserva = Reserva.objects.get()
        self.assertRedirects(respuesta, reverse("reservas:detalle_reserva", args=[reserva.pk]))
        self.assertEqual(reserva.total, Decimal("3000.00"))
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)

    def test_alta_valida_muestra_mensaje_de_exito(self):
        respuesta = self.client.post(reverse("reservas:crear_reserva"), self.datos_alta(), follow=True)
        self.assertTrue(any("quedó confirmada" in m for m in self.mensajes(respuesta)))

    def test_alta_con_solapamiento_muestra_error_y_no_guarda(self):
        crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        respuesta = self.client.post(reverse("reservas:crear_reserva"),
                                     self.datos_alta(ingreso=(self.ingreso + timedelta(days=1)).isoformat(),
                                                     egreso=(self.egreso + timedelta(days=2)).isoformat()))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(any("ya está reservada" in m for m in self.mensajes(respuesta)))
        self.assertEqual(Reserva.objects.count(), 1)

    def test_alta_con_mas_personas_que_camas_muestra_error_y_no_guarda(self):
        respuesta = self.client.post(reverse("reservas:crear_reserva"), self.datos_alta(personas=6))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(any("camas" in m for m in self.mensajes(respuesta)))
        self.assertEqual(Reserva.objects.count(), 0)

    def test_alta_con_egreso_anterior_al_ingreso_marca_el_campo_y_no_guarda(self):
        respuesta = self.client.post(reverse("reservas:crear_reserva"),
                                     self.datos_alta(egreso=(self.ingreso - timedelta(days=1)).isoformat()))
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("egreso", respuesta.context["form"].errors)
        self.assertEqual(Reserva.objects.count(), 0)

    def test_alta_con_ingreso_en_el_pasado_marca_el_campo_y_no_guarda(self):
        respuesta = self.client.post(reverse("reservas:crear_reserva"),
                                     self.datos_alta(ingreso=(self.hoy - timedelta(days=2)).isoformat()))
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("ingreso", respuesta.context["form"].errors)
        self.assertEqual(Reserva.objects.count(), 0)

    def test_crear_reserva_con_egreso_lejano_no_guarda_y_listado_responde_200(self):
        """Reproduce B-01: precio alto y egreso a +1000 años no puede romper el sistema."""
        self.habitacion.precio_noche = Decimal("99999999.00")
        self.habitacion.save()
        lejano = self.hoy.replace(year=self.hoy.year + 1000)
        respuesta = self.client.post(reverse("reservas:crear_reserva"),
                                     self.datos_alta(egreso=lejano.isoformat()))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(Reserva.objects.count(), 0)
        self.assertEqual(self.client.get(reverse("reservas:listar_reservas")).status_code, 200)

    def test_alta_valida_formatea_el_total_con_separadores(self):
        self.habitacion.precio_noche = Decimal("35000.00")
        self.habitacion.save()
        respuesta = self.client.post(reverse("reservas:crear_reserva"), self.datos_alta(), follow=True)
        self.assertTrue(any("$ 105.000,00" in m for m in self.mensajes(respuesta)))

    def test_form_solo_ofrece_huespedes_activos(self):
        inactivo = crear_huesped(documento="ZZ999999", nombre="Baja Total")
        inactivo.dar_de_baja()
        respuesta = self.client.get(reverse("reservas:crear_reserva"))
        ofrecidos = respuesta.context["form"].fields["huesped"].queryset
        self.assertIn(self.huesped, ofrecidos)
        self.assertNotIn(inactivo, ofrecidos)

    def test_form_solo_ofrece_habitaciones_activas(self):
        inactiva = crear_habitacion(numero=9)
        inactiva.dar_de_baja()
        respuesta = self.client.get(reverse("reservas:crear_reserva"))
        ofrecidas = respuesta.context["form"].fields["habitacion"].queryset
        self.assertIn(self.habitacion, ofrecidas)
        self.assertNotIn(inactiva, ofrecidas)

    def test_listado_responde_y_muestra_reservas(self):
        crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        respuesta = self.client.get(reverse("reservas:listar_reservas"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(len(respuesta.context["page_obj"]), 1)

    def test_listado_filtra_por_estado(self):
        confirmada = crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        cancelada = crear_reserva_directa(self.huesped, self.habitacion,
                                          self.ingreso + timedelta(days=20), self.egreso + timedelta(days=20),
                                          estado=Reserva.CANCELADA)
        respuesta = self.client.get(reverse("reservas:listar_reservas"), {"estado": "cancelada"})
        reservas = list(respuesta.context["page_obj"])
        self.assertIn(cancelada, reservas)
        self.assertNotIn(confirmada, reservas)

    def test_listado_filtra_por_texto_del_huesped(self):
        otro = crear_huesped(documento="XY654321", nombre="Marco Rossi", pais="Italia")
        mia = crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        ajena = crear_reserva_directa(otro, self.habitacion,
                                      self.ingreso + timedelta(days=20), self.egreso + timedelta(days=20))
        respuesta = self.client.get(reverse("reservas:listar_reservas"), {"q": "Rossi"})
        reservas = list(respuesta.context["page_obj"])
        self.assertIn(ajena, reservas)
        self.assertNotIn(mia, reservas)

    def test_ver_reservas_de_un_huesped_no_trae_otras(self):
        otro = crear_huesped(documento="AB1234567", nombre="Otro Viajero")
        mia = crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        ajena = crear_reserva_directa(otro, self.habitacion,
                                      self.ingreso + timedelta(days=20), self.egreso + timedelta(days=20))
        respuesta = self.client.get(reverse("reservas:listar_reservas"), {"huesped": self.huesped.pk})
        reservas = list(respuesta.context["page_obj"])
        self.assertIn(mia, reservas)
        self.assertNotIn(ajena, reservas)

    def test_listado_filtra_por_habitacion(self):
        otra = crear_habitacion(numero=4)
        en_tres = crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        en_cuatro = crear_reserva_directa(self.huesped, otra, self.ingreso, self.egreso)
        respuesta = self.client.get(reverse("reservas:listar_reservas"), {"habitacion": otra.pk})
        reservas = list(respuesta.context["page_obj"])
        self.assertIn(en_cuatro, reservas)
        self.assertNotIn(en_tres, reservas)

    def test_listado_con_parametros_invalidos_devuelve_200(self):
        crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        invalidos = [{"habitacion": "abc"}, {"huesped": "99999"}, {"estado": "inventado"},
                     {"page": "xyz"}, {"page": "9999"}, {"habitacion": "abc", "estado": "x", "huesped": "zz"}]
        for parametros in invalidos:
            with self.subTest(parametros=parametros):
                respuesta = self.client.get(reverse("reservas:listar_reservas"), parametros)
                self.assertEqual(respuesta.status_code, 200)

    def test_detalle_responde_200(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        respuesta = self.client.get(reverse("reservas:detalle_reserva", args=[reserva.pk]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context["reserva"], reserva)

    def test_detalle_inexistente_devuelve_404_propio(self):
        respuesta = self.client.get(reverse("reservas:detalle_reserva", args=[99999]))
        self.assertEqual(respuesta.status_code, 404)

    def test_cancelar_por_get_muestra_confirmacion_sin_cambiar(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        respuesta = self.client.get(reverse("reservas:cancelar_reserva", args=[reserva.pk]))
        self.assertEqual(respuesta.status_code, 200)
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)

    def test_cancelar_por_post_cancela(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        respuesta = self.client.post(reverse("reservas:cancelar_reserva", args=[reserva.pk]))
        self.assertRedirects(respuesta, reverse("reservas:detalle_reserva", args=[reserva.pk]))
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.CANCELADA)
        self.assertEqual(Reserva.objects.count(), 1)

    def test_cancelar_libera_las_fechas_para_otra_reserva(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        self.client.post(reverse("reservas:cancelar_reserva", args=[reserva.pk]))
        self.client.post(reverse("reservas:crear_reserva"), self.datos_alta())
        self.assertEqual(Reserva.objects.filter(estado=Reserva.CONFIRMADA).count(), 1)
        self.assertEqual(Reserva.objects.count(), 2)

    def test_cancelar_dos_veces_por_post_no_falla(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        url = reverse("reservas:cancelar_reserva", args=[reserva.pk])
        self.client.post(url)
        respuesta = self.client.post(url, follow=True)
        self.assertRedirects(respuesta, reverse("reservas:detalle_reserva", args=[reserva.pk]))
        self.assertTrue(any("ya estaba cancelada" in m for m in self.mensajes(respuesta)))
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.CANCELADA)

    def test_cancelar_una_cancelada_por_get_redirige_con_aviso(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso,
                                        estado=Reserva.CANCELADA)
        respuesta = self.client.get(reverse("reservas:cancelar_reserva", args=[reserva.pk]))
        self.assertRedirects(respuesta, reverse("reservas:detalle_reserva", args=[reserva.pk]))

    def test_cancelar_una_reserva_terminada_por_post_no_la_modifica(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion,
                                        self.hoy - timedelta(days=10), self.hoy - timedelta(days=7))
        respuesta = self.client.post(reverse("reservas:cancelar_reserva", args=[reserva.pk]))
        self.assertRedirects(respuesta, reverse("reservas:detalle_reserva", args=[reserva.pk]))
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)

    def test_post_sin_csrf_devuelve_403_propio(self):
        cliente = Client(enforce_csrf_checks=True)
        cliente.login(username="recepcion", password="clave-de-prueba-123")
        respuesta = cliente.post(reverse("reservas:crear_reserva"), self.datos_alta())
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(Reserva.objects.count(), 0)


class AutenticacionTest(TestCase):
    """RF-08 (bonus): la gestión pide login; portada y catálogo son públicos."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.usuario = User.objects.create_user("recepcion", password="clave-de-prueba-123")
        self.huesped = crear_huesped()
        self.habitacion = crear_habitacion()
        self.reserva = crear_reserva_directa(self.huesped, self.habitacion,
                                             self.hoy + timedelta(days=5), self.hoy + timedelta(days=8))

    def urls_de_gestion(self):
        return [
            reverse("reservas:listar_reservas"),
            reverse("reservas:crear_reserva"),
            reverse("reservas:detalle_reserva", args=[self.reserva.pk]),
            reverse("reservas:cancelar_reserva", args=[self.reserva.pk]),
            reverse("huespedes:listar_huespedes"),
            reverse("huespedes:crear_huesped"),
            reverse("huespedes:detalle_huesped", args=[self.huesped.pk]),
            reverse("huespedes:editar_huesped", args=[self.huesped.pk]),
            reverse("huespedes:dar_de_baja_huesped", args=[self.huesped.pk]),
            reverse("habitaciones:listar_habitaciones"),
            reverse("habitaciones:crear_habitacion"),
            reverse("habitaciones:editar_habitacion", args=[self.habitacion.pk]),
            reverse("habitaciones:dar_de_baja_habitacion", args=[self.habitacion.pk]),
            reverse("habitaciones:listar_comodidades"),
            reverse("habitaciones:crear_comodidad"),
        ]

    def test_anonimo_es_redirigido_al_login_en_cada_vista_de_gestion(self):
        for url in self.urls_de_gestion():
            with self.subTest(url=url):
                respuesta = self.client.get(url)
                self.assertRedirects(respuesta, f"{reverse('login')}?next={url}")

    def test_anonimo_no_puede_cancelar_por_post(self):
        url = reverse("reservas:cancelar_reserva", args=[self.reserva.pk])
        respuesta = self.client.post(url)
        self.assertRedirects(respuesta, f"{reverse('login')}?next={url}")
        self.reserva.refresh_from_db()
        self.assertEqual(self.reserva.estado, Reserva.CONFIRMADA)

    def test_anonimo_no_puede_crear_reserva_por_post(self):
        url = reverse("reservas:crear_reserva")
        respuesta = self.client.post(url, {
            "huesped": self.huesped.pk, "habitacion": self.habitacion.pk,
            "ingreso": (self.hoy + timedelta(days=30)).isoformat(),
            "egreso": (self.hoy + timedelta(days=32)).isoformat(), "personas": 1})
        self.assertRedirects(respuesta, f"{reverse('login')}?next={url}")
        self.assertEqual(Reserva.objects.count(), 1)

    def test_portada_y_catalogo_son_publicos(self):
        for nombre in ("habitaciones:portada", "habitaciones:catalogo"):
            with self.subTest(nombre=nombre):
                self.assertEqual(self.client.get(reverse(nombre)).status_code, 200)

    def test_pagina_de_login_responde(self):
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)

    def test_login_correcto_redirige_al_listado_de_reservas(self):
        respuesta = self.client.post(reverse("login"), {"username": "recepcion",
                                                         "password": "clave-de-prueba-123"})
        self.assertRedirects(respuesta, reverse("reservas:listar_reservas"))

    def test_login_con_clave_incorrecta_no_inicia_sesion(self):
        respuesta = self.client.post(reverse("login"), {"username": "recepcion", "password": "incorrecta"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_por_post_redirige_a_la_portada(self):
        self.client.login(username="recepcion", password="clave-de-prueba-123")
        respuesta = self.client.post(reverse("logout"))
        self.assertRedirects(respuesta, reverse("habitaciones:portada"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_por_get_devuelve_405(self):
        self.client.login(username="recepcion", password="clave-de-prueba-123")
        respuesta = self.client.get(reverse("logout"))
        self.assertEqual(respuesta.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)

    def test_paginas_de_contrasena_usan_el_estilo_del_sitio(self):
        """D-50: las rutas de contraseña de auth.urls extienden base.html, no el admin."""
        publicas = [reverse("password_reset"), reverse("password_reset_done"),
                    reverse("password_reset_complete")]
        for url in publicas:
            with self.subTest(url=url):
                respuesta = self.client.get(url)
                self.assertEqual(respuesta.status_code, 200)
                self.assertTemplateUsed(respuesta, "base.html")
        self.client.login(username="recepcion", password="clave-de-prueba-123")
        respuesta = self.client.get(reverse("password_change"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "base.html")


class ReservaAdminTest(TestCase):
    """RF-09: el admin de reservas solo consulta y cancela."""

    def setUp(self):
        hoy = timezone.localdate()
        User.objects.create_superuser("admin", password="clave-de-prueba-123")
        self.client.login(username="admin", password="clave-de-prueba-123")
        crear_reserva_directa(crear_huesped(), crear_habitacion(),
                              hoy + timedelta(days=5), hoy + timedelta(days=8))

    def test_admin_lista_reservas_para_superusuario(self):
        respuesta = self.client.get(reverse("admin:reservas_reserva_changelist"))
        self.assertEqual(respuesta.status_code, 200)

    def test_admin_no_permite_agregar_reservas(self):
        respuesta = self.client.get(reverse("admin:reservas_reserva_add"))
        self.assertEqual(respuesta.status_code, 403)


class CargarDemoTest(TestCase):
    """Comando cargar_demo: crea datos, es idempotente y sus datos son válidos."""

    def test_cargar_demo_crea_datos(self):
        call_command("cargar_demo", stdout=StringIO())
        self.assertEqual(Comodidad.objects.count(), 6)
        self.assertEqual(Habitacion.objects.count(), 8)
        self.assertEqual(Huesped.objects.count(), 10)
        self.assertTrue(Reserva.objects.filter(estado=Reserva.CONFIRMADA).exists())
        self.assertTrue(Reserva.objects.filter(estado=Reserva.CANCELADA).exists())
        self.assertTrue(Habitacion.objects.filter(activo=False).exists())

    def test_cargar_demo_dos_veces_no_duplica(self):
        call_command("cargar_demo", stdout=StringIO())
        cantidades = (Comodidad.objects.count(), Habitacion.objects.count(),
                      Huesped.objects.count(), Reserva.objects.count())
        call_command("cargar_demo", stdout=StringIO())
        self.assertEqual(cantidades, (Comodidad.objects.count(), Habitacion.objects.count(),
                                      Huesped.objects.count(), Reserva.objects.count()))

    def test_datos_demo_pasan_full_clean(self):
        call_command("cargar_demo", stdout=StringIO())
        for modelo in (Comodidad, Habitacion, Huesped):
            for obj in modelo.objects.all():
                obj.full_clean()  # no debe lanzar ValidationError
        for reserva in Reserva.objects.all():
            reserva.full_clean(exclude=["ingreso"])  # el ingreso de hoy ya no es "al crear"


class MensajeCapacidadTest(TestCase):
    """RN-03: el mensaje de capacidad concuerda en singular y plural (auditoría de documentación)."""

    def test_mensaje_con_una_cama_va_en_singular(self):
        habitacion = crear_habitacion(numero=7, camas=1)
        with self.assertRaisesMessage(ValidationError, "tiene 1 cama: no puede alojar a 2 personas."):
            servicios.validar_capacidad(habitacion, 2)

    def test_mensaje_con_varias_camas_va_en_plural(self):
        habitacion = crear_habitacion(numero=8, camas=2)
        with self.assertRaisesMessage(ValidationError, "tiene 2 camas: no puede alojar a 3 personas."):
            servicios.validar_capacidad(habitacion, 3)
