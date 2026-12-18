from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from geografia.models import Ciudad, Pais, Provincia

from . import servicios
from .forms import ClienteForm
from .models import Cliente
from .validaciones import validar_dni, validar_nombre, validar_telefono, validar_texto_no_vacio


def datos(**cambios):
    d = {'nombre': 'Ana', 'apellido': 'Ruiz', 'telefono': '221 555-1234', 'dni': '30123456'}
    d.update(cambios)
    return d


def crear_ciudades():
    pais = Pais.objects.create(nombre='Argentina')
    prov = Provincia.objects.create(nombre='Buenos Aires', pais=pais)
    la_plata = Ciudad.objects.create(nombre='La Plata', cod_postal='1900', provincia=prov)
    mdp = Ciudad.objects.create(nombre='Mar del Plata', cod_postal='7600', provincia=prov)
    return la_plata, mdp


# ---------------------------------------------------------------- validaciones.py
class ValidacionesTests(TestCase):
    def test_dni_valido(self):
        validar_dni('30123456')
        validar_dni('1234567')

    def test_dni_invalido(self):
        for malo in ('123456', '123456789', '12.345.678', '12ab5678', ' '):
            with self.assertRaises(ValidationError, msg=malo):
                validar_dni(malo)

    def test_telefono_valido(self):
        validar_telefono('+54 9 221 555-1234')
        validar_telefono('(0221) 4551234')

    def test_telefono_invalido(self):
        for malo in ('abc', '12345', '(((((())', '   ', ''):
            with self.assertRaises(ValidationError, msg=malo):
                validar_telefono(malo)

    def test_nombre_valido_e_invalido(self):
        validar_nombre('Ana')
        for malo in (None, '', '    ', 'a' * 101):
            with self.assertRaises(ValidationError):
                validar_nombre(malo)

    def test_texto_no_vacio(self):
        validar_texto_no_vacio('hola')
        with self.assertRaises(ValidationError):
            validar_texto_no_vacio('   ')

    def test_mensajes_con_espacios(self):
        with self.assertRaises(ValidationError) as cm:
            validar_dni('abc')
        self.assertIn('numéricos, sin', cm.exception.messages[0])


# ---------------------------------------------------------------- models.py
class ClienteModeloTests(TestCase):
    def test_cliente_valido_se_guarda(self):
        c = Cliente.objects.create(**datos())
        self.assertEqual(str(c), 'Ana Ruiz (DNI: 30123456)')

    def test_save_valida_sin_pasar_por_formulario(self):
        with self.assertRaises(ValidationError):
            Cliente.objects.create(**datos(dni='abc'))

    def test_dni_unico(self):
        Cliente.objects.create(**datos())
        with self.assertRaises(ValidationError):
            Cliente.objects.create(**datos(nombre='Otro'))

    def test_apellido_solo_espacios_invalido(self):
        with self.assertRaises(ValidationError):
            Cliente.objects.create(**datos(apellido='   '))

    def test_clean_quita_espacios_sobrantes(self):
        c = Cliente.objects.create(**datos(nombre='  Ana  ', telefono=' 2215551234 '))
        self.assertEqual((c.nombre, c.telefono), ('Ana', '2215551234'))

    def test_ordenado_por_apellido_y_nombre(self):
        Cliente.objects.create(**datos(dni='30000002', apellido='Zárate'))
        Cliente.objects.create(**datos(dni='30000001', apellido='Alonso'))
        self.assertEqual([c.apellido for c in Cliente.objects.all()], ['Alonso', 'Zárate'])

    def test_ciudades_son_opcionales(self):
        c = Cliente.objects.create(**datos())
        self.assertIsNone(c.ciudad)
        self.assertIsNone(c.zona_de_busqueda)

    def test_zona_de_busqueda(self):
        la_plata, mdp = crear_ciudades()
        c = Cliente.objects.create(**datos(), ciudad=la_plata)
        self.assertEqual(c.zona_de_busqueda, la_plata)
        c.ciudad_actual = mdp
        self.assertEqual(c.zona_de_busqueda, mdp)


# ---------------------------------------------------------------- forms.py
class ClienteFormTests(TestCase):
    def test_formulario_valido_guarda(self):
        f = ClienteForm(datos())
        self.assertTrue(f.is_valid(), f.errors)
        f.save()
        self.assertEqual(Cliente.objects.count(), 1)

    def test_apellido_obligatorio(self):
        f = ClienteForm(datos(apellido=''))
        self.assertFalse(f.is_valid())
        self.assertIn('apellido', f.errors)

    def test_dni_invalido(self):
        f = ClienteForm(datos(dni='12ab'))
        self.assertFalse(f.is_valid())
        self.assertIn('dni', f.errors)

    def test_dni_repetido(self):
        Cliente.objects.create(**datos())
        f = ClienteForm(datos(nombre='Otro'))
        self.assertFalse(f.is_valid())
        self.assertIn('dni', f.errors)

    def test_acepta_ciudades(self):
        la_plata, mdp = crear_ciudades()
        f = ClienteForm(datos(ciudad=la_plata.pk, ciudad_actual=mdp.pk))
        self.assertTrue(f.is_valid(), f.errors)


# ---------------------------------------------------------------- servicios.py
class ServicioTests(TestCase):
    def setUp(self):
        self.la_plata, self.mdp = crear_ciudades()
        self.cliente = Cliente.objects.create(**datos(), ciudad=self.la_plata, ciudad_actual=self.mdp)

    def test_busca_en_ciudad_actual_por_defecto(self):
        self.assertEqual(servicios.ciudad_para_busqueda(self.cliente), self.mdp)

    def test_busca_en_residencia(self):
        self.assertEqual(
            servicios.ciudad_para_busqueda(self.cliente, servicios.ZONA_RESIDENCIA), self.la_plata)

    def test_sin_ciudad_actual_usa_residencia(self):
        self.cliente.ciudad_actual = None
        self.assertEqual(servicios.ciudad_para_busqueda(self.cliente), self.la_plata)

    def test_sin_ninguna_ciudad_falla(self):
        c = Cliente.objects.create(**datos(dni='30999888'))
        with self.assertRaises(ValidationError):
            servicios.ciudad_para_busqueda(c)


# ---------------------------------------------------------------- views.py
class ClienteVistasTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        staff = get_user_model().objects.create_user('staff', password='x', is_staff=True)
        self.client.force_login(staff)

    def test_lista(self):
        Cliente.objects.create(**datos())
        r = self.client.get(reverse('cliente:lista'))
        self.assertContains(r, 'Ruiz, Ana')

    def test_lista_vacia(self):
        self.assertContains(self.client.get(reverse('cliente:lista')), 'No hay clientes todavía')

    def test_crear_valido_muestra_mensaje(self):
        r = self.client.post(reverse('cliente:crear'), datos(), follow=True)
        self.assertContains(r, 'Cliente creado correctamente')
        self.assertEqual(Cliente.objects.count(), 1)

    def test_crear_invalido_no_guarda_y_muestra_error(self):
        r = self.client.post(reverse('cliente:crear'), datos(dni='xx'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Revisá los datos ingresados')
        self.assertEqual(Cliente.objects.count(), 0)

    def test_detalle(self):
        c = Cliente.objects.create(**datos())
        self.assertContains(self.client.get(reverse('cliente:detalle', args=[c.pk])), '30123456')

    def test_detalle_funciona_con_o_sin_app_de_reservas(self):
        c = Cliente.objects.create(**datos())
        r = self.client.get(reverse('cliente:detalle', args=[c.pk]))
        self.assertEqual(r.status_code, 200)
        if hasattr(Cliente, 'reservas'):
            self.assertContains(r, 'Reservas del cliente')
        else:
            self.assertNotContains(r, 'Reservas del cliente')

    def test_editar(self):
        c = Cliente.objects.create(**datos())
        self.client.post(reverse('cliente:editar', args=[c.pk]), datos(nombre='Anita'))
        c.refresh_from_db()
        self.assertEqual(c.nombre, 'Anita')

    def test_editar_mantiene_su_propio_dni(self):
        c = Cliente.objects.create(**datos())
        r = self.client.post(reverse('cliente:editar', args=[c.pk]), datos(), follow=True)
        self.assertContains(r, 'actualizado correctamente')

    def test_eliminar(self):
        c = Cliente.objects.create(**datos())
        r = self.client.post(reverse('cliente:eliminar', args=[c.pk]), follow=True)
        self.assertContains(r, 'eliminado correctamente')
        self.assertEqual(Cliente.objects.count(), 0)

    def test_cliente_inexistente_da_404(self):
        self.assertEqual(self.client.get(reverse('cliente:detalle', args=[999])).status_code, 404)


class ClienteUsuarioTests(TestCase):
    """Vínculo opcional Cliente <-> cuenta de usuario (para el futuro login)."""

    def crear(self, **extra):
        datos = {'nombre': 'Ana', 'apellido': 'Ruiz', 'telefono': '2215551234', 'dni': '30111222'}
        datos.update(extra)
        return Cliente.objects.create(**datos)

    def test_el_usuario_es_opcional(self):
        cliente = self.crear()
        self.assertIsNone(cliente.usuario)

    def test_se_vincula_con_una_cuenta_y_se_accede_desde_el_usuario(self):
        from django.contrib.auth import get_user_model
        user = get_user_model().objects.create_user('ana', password='x')
        cliente = self.crear(usuario=user)
        self.assertEqual(user.cliente, cliente)

    def test_una_cuenta_no_puede_tener_dos_clientes(self):
        from django.contrib.auth import get_user_model
        from django.db import IntegrityError, transaction
        user = get_user_model().objects.create_user('ana', password='x')
        self.crear(usuario=user)
        with self.assertRaises((ValidationError, IntegrityError)):
            with transaction.atomic():
                self.crear(dni='30999888', usuario=user)

    def test_el_formulario_publico_no_expone_el_usuario(self):
        self.assertNotIn('usuario', ClienteForm().fields)

    def test_eliminar_la_cuenta_elimina_al_cliente(self):
        from django.contrib.auth import get_user_model
        user = get_user_model().objects.create_user('ana', password='x')
        self.crear(usuario=user)
        user.delete()
        self.assertFalse(Cliente.objects.exists())


class MiPerfilTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        self.usuario = get_user_model().objects.create_user('ana', password='x')
        self.cliente = self.crear(usuario=self.usuario)

    def crear(self, **extra):
        datos = {'nombre': 'Ana', 'apellido': 'Ruiz', 'telefono': '2215551234', 'dni': '30111222'}
        datos.update(extra)
        return Cliente.objects.create(**datos)

    def test_anonimo_no_puede_ver_su_perfil(self):
        r = self.client.get(reverse('cliente:mi_perfil'))
        self.assertEqual(r.status_code, 302)

    def test_ve_y_edita_su_propio_perfil(self):
        self.client.force_login(self.usuario)
        r = self.client.get(reverse('cliente:mi_perfil'))
        self.assertEqual(r.context['object'], self.cliente)

        r = self.client.post(reverse('cliente:mi_perfil'), {
            'nombre': 'Ana', 'apellido': 'Ruiz', 'telefono': '2219998888', 'dni': '30111222',
        })
        self.assertRedirects(r, reverse('cliente:mi_perfil'))
        self.cliente.refresh_from_db()
        self.assertEqual(self.cliente.telefono, '2219998888')

    def test_usuario_sin_cliente_asociado_es_redirigido(self):
        from django.contrib.auth import get_user_model
        huerfano = get_user_model().objects.create_user('sincliente', password='x')
        self.client.force_login(huerfano)
        r = self.client.get(reverse('cliente:mi_perfil'))
        self.assertRedirects(r, reverse('inicio'))
