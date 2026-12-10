from datetime import timedelta

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from categorias.models import Categoria
from usuarios import servicios as servicios_usuarios
from usuarios.models import Rol, Usuario

from . import servicios
from .models import Asignacion, Comentario, Ticket

CLAVE = "Clave.Segura2026"


class BaseTicketTests(TestCase):
    def setUp(self):
        crear = servicios_usuarios.crear_usuario
        # "Usuario externo" y "Soporte" ya los crea la migración inicial de roles.
        externo = Rol.objects.get_or_create(nombre="Usuario externo", defaults={"interno": False})[0]
        self.soporte = Rol.objects.get_or_create(nombre="Soporte", defaults={"interno": True})[0]
        self.administracion = Rol.objects.create(nombre="Área Administrativa", interno=True)
        self.ana = crear(nombre="Ana Pérez", legajo="10234", email="ana@empresa.com", rol=externo, clave=CLAVE)
        self.juan = crear(nombre="Juan Gómez", legajo="10567", email="juan@empresa.com", rol=externo, clave=CLAVE)
        self.laura = crear(nombre="Laura Sosa", legajo="20001", email="laura@soporte.com", rol=self.soporte, clave=CLAVE)
        self.martin = crear(nombre="Martín Ríos", legajo="20002", email="martin@soporte.com", rol=self.soporte, clave=CLAVE)
        self.pablo = crear(nombre="Pablo Courtis", legajo="20005", email="pablo@admin.com", rol=self.administracion, clave=CLAVE)
        self.categoria = Categoria.objects.create(nombre="Redes", prioridad=1)

    def nuevo_ticket(self, usuario=None):
        return servicios.crear_ticket(
            usuario=usuario or self.ana,
            categoria=self.categoria,
            asunto="Sin internet",
            descripcion="No tengo conexión desde esta mañana.",
        )

    def ticket_en_curso(self):
        return servicios.asignar_ticket(self.nuevo_ticket(), self.laura, por=self.laura)

    def ingresar(self, usuario):
        self.client.login(username=usuario.legajo, password=CLAVE)


class TicketModeloTests(BaseTicketTests):
    def ticket(self, **datos):
        base = {"usuario": self.ana, "categoria": self.categoria, "asunto": "Hola",
                "descripcion": "Descripción suficientemente larga."}
        base.update(datos)
        return Ticket(**base)

    def test_ticket_valido(self):
        self.ticket().full_clean()  # no debe lanzar error

    def test_descripcion_corta_es_invalida(self):
        with self.assertRaises(ValidationError) as ctx:
            self.ticket(descripcion="corta").full_clean()
        self.assertIn("descripcion", ctx.exception.message_dict)

    def test_asunto_en_blanco_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self.ticket(asunto="   ").full_clean()
        self.assertIn("asunto", ctx.exception.message_dict)

    def test_fecha_futura_es_invalida(self):
        with self.assertRaises(ValidationError) as ctx:
            self.ticket(fecha=timezone.now() + timedelta(days=2)).full_clean()
        self.assertIn("fecha", ctx.exception.message_dict)

    def test_fecha_cierre_anterior_a_apertura_es_invalida(self):
        ahora = timezone.now()
        with self.assertRaises(ValidationError) as ctx:
            self.ticket(fecha=ahora, fecha_cierre=ahora - timedelta(hours=1)).full_clean()
        self.assertIn("fecha_cierre", ctx.exception.message_dict)

    def test_cerrado_sin_respuesta_es_invalido_en_el_modelo(self):
        with self.assertRaises(ValidationError) as ctx:
            self.ticket(estado=Ticket.CERRADO, asignado_a=self.laura).full_clean()
        self.assertIn("respuesta", ctx.exception.message_dict)

    def test_en_curso_sin_asignar_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self.ticket(estado=Ticket.EN_CURSO).full_clean()
        self.assertIn("asignado_a", ctx.exception.message_dict)

    def test_asignado_a_un_externo_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self.ticket(estado=Ticket.EN_CURSO, asignado_a=self.juan).full_clean()
        self.assertIn("asignado_a", ctx.exception.message_dict)

    def test_comentario_vacio_es_invalido(self):
        ticket = self.nuevo_ticket()
        with self.assertRaises(ValidationError):
            Comentario(ticket=ticket, autor=self.ana, texto="   ").full_clean()


class ReglasDeNegocioTests(BaseTicketTests):
    # --- Regla 1: estados con orden fijo ---
    def test_crear_ticket_arranca_abierto_y_sin_asignar(self):
        ticket = self.nuevo_ticket()
        self.assertEqual(ticket.estado, Ticket.ABIERTO)
        self.assertIsNone(ticket.asignado_a)

    def test_asignar_pasa_a_en_curso(self):
        ticket = self.ticket_en_curso()
        self.assertEqual(ticket.estado, Ticket.EN_CURSO)
        self.assertEqual(ticket.asignado_a, self.laura)
        self.assertIsNotNone(ticket.fecha_asignacion)

    def test_no_se_saltea_en_curso(self):
        ticket = self.nuevo_ticket()
        with self.assertRaises(ValidationError):
            servicios.resolver_ticket(ticket, "Reiniciá el router.", por=self.laura)
        ticket.refresh_from_db()
        self.assertEqual(ticket.estado, Ticket.ABIERTO)

    def test_no_se_vuelve_atras(self):
        ticket = self.ticket_en_curso()
        with self.assertRaises(ValidationError):
            servicios.cambiar_estado(ticket, Ticket.ABIERTO)

    # --- Regla 2: no se cierra sin respuesta ---
    def test_no_se_cierra_sin_respuesta(self):
        ticket = self.ticket_en_curso()
        with self.assertRaises(ValidationError):
            servicios.resolver_ticket(ticket, "   ", por=self.laura)
        ticket.refresh_from_db()
        self.assertEqual(ticket.estado, Ticket.EN_CURSO)

    def test_se_cierra_con_respuesta(self):
        ticket = servicios.resolver_ticket(self.ticket_en_curso(), "Se cambió el cable.", por=self.laura)
        self.assertEqual(ticket.estado, Ticket.CERRADO)
        self.assertIsNotNone(ticket.fecha_cierre)

    # --- Permisos ---
    def test_un_interno_no_abre_tickets(self):
        with self.assertRaises(ValidationError):
            self.nuevo_ticket(usuario=self.laura)

    def test_un_externo_no_asigna_ni_resuelve(self):
        ticket = self.nuevo_ticket()
        with self.assertRaises(ValidationError):
            servicios.asignar_ticket(ticket, self.laura, por=self.ana)
        ticket = self.ticket_en_curso()
        with self.assertRaises(ValidationError):
            servicios.resolver_ticket(ticket, "Listo.", por=self.ana)

    def test_reasignar_a_otro_interno(self):
        ticket = servicios.asignar_ticket(self.ticket_en_curso(), self.martin, por=self.laura)
        self.assertEqual(ticket.asignado_a, self.martin)
        self.assertEqual(ticket.estado, Ticket.EN_CURSO)

    # --- Derivación entre áreas (historial) ---
    def test_derivar_a_otra_area_queda_en_el_historial(self):
        ticket = servicios.asignar_ticket(self.ticket_en_curso(), self.pablo, por=self.laura)
        pasos = list(ticket.asignaciones.values_list("asignado__nombre", "area__nombre"))
        self.assertEqual(pasos, [("Laura Sosa", "Soporte"), ("Pablo Courtis", "Área Administrativa")])
        self.assertEqual(ticket.asignaciones.last().por, self.laura)

    def test_otra_area_puede_resolver_el_ticket_derivado(self):
        ticket = servicios.asignar_ticket(self.ticket_en_curso(), self.pablo, por=self.laura)
        ticket = servicios.resolver_ticket(ticket, "Alta realizada.", por=self.pablo)
        self.assertEqual(ticket.estado, Ticket.CERRADO)

    def test_el_historial_guarda_el_area_de_ese_momento(self):
        ticket = self.ticket_en_curso()
        self.laura.rol = self.administracion
        self.laura.save()
        self.assertEqual(ticket.asignaciones.first().area, self.soporte)

    def test_no_se_deriva_a_quien_ya_lo_tiene(self):
        ticket = self.ticket_en_curso()
        with self.assertRaises(ValidationError):
            servicios.asignar_ticket(ticket, self.laura, por=self.laura)
        self.assertEqual(ticket.asignaciones.count(), 1)

    def test_asignacion_a_un_externo_es_invalida(self):
        asignacion = Asignacion(ticket=self.nuevo_ticket(), asignado=self.juan, area=self.juan.rol, por=self.laura)
        with self.assertRaises(ValidationError):
            asignacion.full_clean()

    def test_comentan_el_solicitante_y_los_internos_pero_no_otro_externo(self):
        ticket = self.nuevo_ticket()
        servicios.comentar(ticket, self.laura, "¿Probaste reiniciar el router?")
        servicios.comentar(ticket, self.ana, "Sí, y sigue igual.")
        with self.assertRaises(ValidationError):
            servicios.comentar(ticket, self.juan, "Me meto en un ticket ajeno.")
        self.assertEqual(ticket.comentarios.count(), 2)

    def test_ticket_cerrado_no_admite_comentarios(self):
        ticket = servicios.resolver_ticket(self.ticket_en_curso(), "Listo.", por=self.laura)
        with self.assertRaises(ValidationError):
            servicios.comentar(ticket, self.ana, "Gracias!")


class TicketVistasTests(BaseTicketTests):
    def test_sin_ingresar_redirige_al_login(self):
        respuesta = self.client.get(reverse("tickets:listado"))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn(reverse("login"), respuesta.url)

    def test_alta_queda_a_nombre_de_quien_ingreso(self):
        self.ingresar(self.ana)
        respuesta = self.client.post(reverse("tickets:alta"), {
            "categoria": self.categoria.pk, "asunto": "Impresora",
            "descripcion": "La impresora no imprime nada.", "usuario": self.juan.pk,
        }, follow=True)
        self.assertContains(respuesta, "Se abrió el ticket")
        self.assertEqual(Ticket.objects.get().usuario, self.ana)

    def test_externo_solo_ve_sus_tickets(self):
        propio = self.nuevo_ticket(self.ana)
        ajeno = self.nuevo_ticket(self.juan)
        self.ingresar(self.ana)
        respuesta = self.client.get(reverse("tickets:listado"))
        self.assertIn(propio, respuesta.context["tickets"])
        self.assertNotIn(ajeno, respuesta.context["tickets"])
        self.assertEqual(self.client.get(reverse("tickets:detalle", args=[ajeno.pk])).status_code, 404)

    def test_interno_ve_todos_y_filtra_sin_asignar(self):
        sin_asignar = self.nuevo_ticket(self.ana)
        asignado = self.ticket_en_curso()
        self.ingresar(self.laura)
        respuesta = self.client.get(reverse("tickets:listado"), {"asignacion": "sin_asignar"})
        self.assertIn(sin_asignar, respuesta.context["tickets"])
        self.assertNotIn(asignado, respuesta.context["tickets"])

    def test_interno_asigna_y_resuelve_desde_la_web(self):
        ticket = self.nuevo_ticket()
        self.ingresar(self.laura)
        self.client.post(reverse("tickets:asignar", args=[ticket.pk]), {"asignado": self.martin.pk})
        self.client.post(reverse("tickets:resolver", args=[ticket.pk]), {"respuesta": "Cable cambiado."})
        ticket.refresh_from_db()
        self.assertEqual(ticket.asignado_a, self.martin)
        self.assertEqual(ticket.estado, Ticket.CERRADO)

    def test_externo_ve_la_solucion_y_los_comentarios(self):
        ticket = self.ticket_en_curso()
        servicios.comentar(ticket, self.laura, "Estamos revisando el router.")
        servicios.resolver_ticket(ticket, "Se cambió el cable de red.", por=self.laura)
        self.ingresar(self.ana)
        respuesta = self.client.get(reverse("tickets:detalle", args=[ticket.pk]))
        self.assertContains(respuesta, "Estamos revisando el router.")
        self.assertContains(respuesta, "Se cambió el cable de red.")

    def test_cerrar_sin_respuesta_muestra_mensaje(self):
        ticket = self.ticket_en_curso()
        self.ingresar(self.laura)
        respuesta = self.client.post(reverse("tickets:resolver", args=[ticket.pk]), {"respuesta": ""}, follow=True)
        self.assertContains(respuesta, "No se puede cerrar un ticket sin respuesta.")

    def test_no_se_borra_usuario_con_tickets(self):
        self.nuevo_ticket()
        self.ingresar(self.laura)
        self.client.post(reverse("usuarios:baja", args=[self.ana.pk]))
        self.assertTrue(Usuario.objects.filter(pk=self.ana.pk).exists())

    def test_filtro_de_mi_area(self):
        de_soporte = self.ticket_en_curso()
        de_administracion = servicios.asignar_ticket(self.ticket_en_curso(), self.pablo, por=self.laura)
        self.ingresar(self.pablo)
        respuesta = self.client.get(reverse("tickets:listado"), {"asignacion": "mi_area"})
        self.assertIn(de_administracion, respuesta.context["tickets"])
        self.assertNotIn(de_soporte, respuesta.context["tickets"])

    def test_el_externo_ve_por_que_areas_paso_su_ticket(self):
        servicios.asignar_ticket(self.ticket_en_curso(), self.pablo, por=self.laura)
        self.ingresar(self.ana)
        respuesta = self.client.get(reverse("tickets:detalle", args=[Ticket.objects.get().pk]))
        self.assertContains(respuesta, "Derivado")
        self.assertContains(respuesta, "Área Administrativa")

    def test_inicio_responde(self):
        self.ingresar(self.ana)
        self.assertEqual(self.client.get(reverse("inicio")).status_code, 200)

    def test_el_detalle_se_puede_pedir_para_el_modal(self):
        ticket = self.nuevo_ticket()
        self.ingresar(self.ana)
        respuesta = self.client.get(reverse("tickets:detalle", args=[ticket.pk]), HTTP_X_MODAL="1")
        self.assertTemplateUsed(respuesta, "tickets/modal_detalle.html")
        self.assertContains(respuesta, "data-modal-contenido")
        self.assertNotContains(respuesta, "menu-pildora")  # sin el menú: es solo el contenido

    def test_alta_desde_el_modal_muestra_el_ticket_creado(self):
        self.ingresar(self.ana)
        respuesta = self.client.post(reverse("tickets:alta"), {
            "categoria": self.categoria.pk, "asunto": "Impresora",
            "descripcion": "La impresora no imprime nada.",
        }, HTTP_X_MODAL="1", follow=True)
        self.assertTemplateUsed(respuesta, "tickets/modal_detalle.html")
        self.assertContains(respuesta, "Se abrió el ticket")

    def test_los_comentarios_propios_se_marcan_como_mios(self):
        ticket = self.ticket_en_curso()
        servicios.comentar(ticket, self.laura, "Estamos revisando el router.")
        servicios.comentar(ticket, self.ana, "Gracias, sigo sin conexión.")
        servicios.comentar(ticket, self.ana, "Te aviso si vuelve.")
        self.ingresar(self.ana)
        hilo = self.client.get(reverse("tickets:detalle", args=[ticket.pk])).context["hilo"]
        tandas = [t for t in hilo if "autor" in t]
        self.assertEqual([(t["autor"], t["mio"], len(t["mensajes"])) for t in tandas],
                         [(self.laura, False, 1), (self.ana, True, 2)])
