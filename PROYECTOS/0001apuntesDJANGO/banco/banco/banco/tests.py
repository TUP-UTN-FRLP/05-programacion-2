from django.test import TestCase


class RuteoBancoTests(TestCase):
    """Apunte 05, paso 3: el proyecto define los prefijos y cada app el resto."""

    def test_raiz_muestra_inicio_html(self):
        respuesta = self.client.get("/")
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta["Content-Type"], "text/html; charset=utf-8")
        self.assertContains(respuesta, "Bienvenidos al Banco")
        self.assertContains(respuesta, 'href="/cuentas/"')
        self.assertContains(respuesta, 'href="/titulares/"')
        self.assertContains(respuesta, 'href="/geografica/"')

    def test_url_inexistente_responde_404(self):
        # Apunte 05, paso 4: 404 = ninguna ruta coincide.
        self.assertEqual(self.client.get("/no-existe/").status_code, 404)

    def test_admin_requiere_login(self):
        respuesta = self.client.get("/admin/")
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn("/admin/login/", respuesta["Location"])
