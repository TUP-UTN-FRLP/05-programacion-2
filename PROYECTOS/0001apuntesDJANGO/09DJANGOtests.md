# Guía: Tests en Django y cómo usar IA para escribirlos

Proyecto: **BANCO**
Apps: `titulares`, `cuentas`

En esta guía vemos qué tipos de test existen, qué probar en BANCO, cómo pedirle a una IA que nos ayude a escribirlos sin depender de ella, y qué modelo conviene usar.

---

## Qué vamos a hacer

1. Entender los tipos de test.
2. Elegir qué probar en BANCO.
3. Escribir tests a mano para validaciones y reglas de negocio.
4. Usar IA para generar más tests, revisándolos.
5. Elegir el modelo adecuado para cada tarea.
6. Conocer otros proveedores de IA y cómo compararlos.
7. Usar modelos locales con Ollama, en la propia máquina o en la red del laboratorio.
8. Elegir una herramienta para trabajar con varios agentes (Cline u otra).

---

## Conceptos clave

- **Test unitario:** prueba una función o un método aislado. Ejemplo: `digito_verificador()`.
- **Test de integración:** prueba varias piezas juntas. Ejemplo: un formulario que valida y guarda en la base.
- **Test de vista (funcional):** hace un pedido HTTP y revisa la respuesta. Ejemplo: `POST` a `suspender` cambia el estado.
- **Test de regresión:** se escribe cuando aparece un bug, para que no vuelva.
- **`TestCase`:** clase de Django que crea una base temporal y revierte cada test. Los tests no se pisan entre sí.
- **`Client`:** simula un navegador. Permite hacer `get` y `post` sin levantar el servidor.
- **Fixture o helper:** función que arma datos repetidos (un titular, una cuenta).

---

## Paso 1: Tipos de test

**Trabajamos en:** la carpeta que contiene `manage.py`.

| Tipo | Qué prueba | Ejemplo en BANCO | Velocidad |
|---|---|---|---|
| Unitario | Una función pura | `digito_verificador('2030123456')` | Muy rápido |
| Modelo | Reglas del modelo | `suspender()` pone `activo=False` y fija fecha | Rápido |
| Formulario | Validación y limpieza | CUIL con dígito mal da error | Rápido |
| Vista | Respuesta HTTP y permisos | `POST` a `suspender` sin CSRF no cambia nada | Medio |
| Admin | Permisos y formsets | Guardar cuenta sin titulares da error | Medio |
| Integración | Varias capas juntas | Buscar CUIL y agregarlo a una cuenta | Medio |

> **Nota:** para BANCO conviene empezar por unitarios y de formulario, que son los más baratos y los que más errores detectan (las validaciones).

**Qué hay que notar:**

- **Pirámide:** muchos tests rápidos abajo, pocos lentos arriba.
- **Un test prueba una sola cosa:** si falla, se sabe qué se rompió.

---

## Paso 2: Qué probar en BANCO

**Objetivo:** priorizar según el riesgo.

1. **Validadores de CUIT/CUIL** (`titulares/validadores.py`): prefijo, longitud, dígito verificador.
2. **Formulario de persona física** (`titulares/forms.py`): CUIL obligatorio, coincidencia con DNI, edad.
3. **Buscador** (`titulares/views.py`, `buscar`): solo CUIT/CUIL, número inválido responde error sin buscar.
4. **Reglas de suspensión**: suspender titular suspende cuentas sin otro titular activo; reactivar cuenta sin titulares activos da error.
5. **Admin de cuentas**: no permite cuenta sin titulares; no permite borrar.

**Qué hay que notar:**

- **Riesgo:** las validaciones deciden qué datos entran a la base. Se prueban primero.

---

## Paso 3: Tests del validador (unitarios)

**Trabajamos en:** `titulares/tests/test_validadores.py`.

1. Crear la carpeta `titulares/tests/` con un archivo vacío `__init__.py`.
2. Crear `titulares/tests/test_validadores.py`:

   ```python
   from django.core.exceptions import ValidationError
   from django.test import SimpleTestCase

   from titulares.validadores import (
       digito_verificador,
       error_cuit_cuil,
       validar_cuit_cuil,
   )


   class DigitoVerificadorTests(SimpleTestCase):
       def test_calcula_el_digito_correcto(self):
           # 20-30123456-3: los diez primeros dígitos dan 3.
           self.assertEqual(digito_verificador('2030123456'), 3)

       def test_resto_11_da_cero(self):
           # Cuando 11 - suma % 11 es 11, el dígito es 0.
           self.assertEqual(digito_verificador('0000000000'), 0)


   class ErrorCuitCuilTests(SimpleTestCase):
       def test_cuit_valido_no_da_error(self):
           self.assertIsNone(error_cuit_cuil('20301234563'))

       def test_debe_tener_once_digitos(self):
           self.assertIn('11 dígitos', error_cuit_cuil('2030123456'))

       def test_no_acepta_guiones(self):
           self.assertIn('11 dígitos', error_cuit_cuil('20-30123456-3'))

       def test_prefijo_invalido(self):
           self.assertIn('prefijo', error_cuit_cuil('10301234563'))

       def test_digito_verificador_incorrecto(self):
           self.assertIn('dígito verificador', error_cuit_cuil('20301234564'))

       def test_vacio(self):
           self.assertIn('11 dígitos', error_cuit_cuil(''))
           self.assertIn('11 dígitos', error_cuit_cuil(None))


   class ValidarCuitCuilTests(SimpleTestCase):
       def test_lanza_validation_error_si_es_invalido(self):
           with self.assertRaises(ValidationError):
               validar_cuit_cuil('20301234564')

       def test_no_lanza_si_es_valido(self):
           validar_cuit_cuil('20301234563')
   ```

   > **Nota:** los números de prueba deben tener dígito verificador correcto. Si un test de "válido" falla, revisar el número con `digito_verificador` antes de culpar al código.

3. Ejecutar:

   ```bash
   ..\.venv\Scripts\python.exe manage.py test titulares.tests.test_validadores -v 2
   ```

**Qué hay que notar:**

- **`SimpleTestCase`:** no toca la base de datos. Es el más rápido.
- **Un caso por test:** cada `def test_...` describe una situación.
- **Casos borde:** vacío, `None`, guiones, longitud incorrecta. Ahí fallan la mayoría de las validaciones.

---

## Paso 4: Tests de formulario

**Trabajamos en:** `titulares/tests/test_forms.py`.

1. Crear `titulares/tests/test_forms.py`:

   ```python
   from django.test import TestCase

   from titulares.forms import PersonaFisicaForm


   DATOS_VALIDOS = {
       'nombre': 'Juan',
       'apellido': 'Pérez',
       'dni': '30123456',
       'cuil': '20301234563',
       'edad': 40,
       'email': 'juan@example.com',
       'telefono': '',
   }


   class PersonaFisicaFormTests(TestCase):
       def _form(self, **cambios):
           datos = {**DATOS_VALIDOS, **cambios}
           return PersonaFisicaForm(data=datos)

       def test_datos_validos(self):
           self.assertTrue(self._form().is_valid())

       def test_cuil_es_obligatorio(self):
           form = self._form(cuil='')
           self.assertFalse(form.is_valid())
           self.assertIn('cuil', form.errors)

       def test_cuil_con_digito_incorrecto(self):
           form = self._form(cuil='20301234564')
           self.assertFalse(form.is_valid())
           self.assertIn('dígito verificador', form.errors['cuil'][0])

       def test_cuil_no_coincide_con_dni(self):
           # Dígito verificador correcto, pero el DNI del CUIL es otro.
           form = self._form(cuil='27345678900')
           self.assertFalse(form.is_valid())
           self.assertIn('no corresponde al DNI', form.errors['cuil'][0])

       def test_dni_con_puntos_es_invalido(self):
           form = self._form(dni='30.123.456')
           self.assertFalse(form.is_valid())
           self.assertIn('dni', form.errors)

       def test_edad_fuera_de_rango(self):
           form = self._form(edad=130)
           self.assertFalse(form.is_valid())
           self.assertIn('edad', form.errors)
   ```

   > **Nota:** `27345678900` tiene dígito verificador correcto y su DNI interno (`34567890`) no coincide con `30123456`. Si cambiás números, calcular el dígito con `digito_verificador`.

2. Ejecutar:

   ```bash
   ..\.venv\Scripts\python.exe manage.py test titulares.tests.test_forms -v 2
   ```

**Qué hay que notar:**

- **`TestCase` vs `SimpleTestCase`:** `TestCase` crea base temporal. Lo usamos porque el formulario consulta la base para ver si el DNI ya existe.
- **Probar el error, no solo el éxito:** la mitad de los tests deben buscar errores.

---

## Paso 5: Tests de modelo (reglas de suspensión)

**Trabajamos en:** `titulares/tests/test_modelos.py` y `cuentas/tests/test_modelos.py`.

1. Crear `titulares/tests/test_modelos.py`:

   ```python
   from django.test import TestCase

   from cuentas.models import Titularidad, CuentaAhorro
   from titulares.models import PersonaFisica


   def crear_persona(dni='30123456', cuil='20301234563'):
       return PersonaFisica.objects.create(
           nombre='Juan', apellido='Pérez', dni=dni, cuil=cuil, edad=40)


   class SuspensionTitularTests(TestCase):
       def test_suspender_marca_fecha(self):
           persona = crear_persona()
           persona.suspender()
           persona.refresh_from_db()
           self.assertFalse(persona.activo)
           self.assertIsNotNone(persona.fecha_suspension)

       def test_suspender_cuenta_sin_otro_titular_activo(self):
           persona = crear_persona()
           cuenta = CuentaAhorro.objects.create(tasa_interes_anual=1)
           Titularidad.objects.create(cuenta=cuenta, titular=persona)

           persona.suspender()
           cuenta.refresh_from_db()
           self.assertFalse(cuenta.activa)

       def test_no_suspende_cuenta_compartida(self):
           juan = crear_persona()
           ana = crear_persona(dni='31123456', cuil='27311234566')
           cuenta = CuentaAhorro.objects.create(tasa_interes_anual=1)
           Titularidad.objects.create(cuenta=cuenta, titular=juan)
           Titularidad.objects.create(cuenta=cuenta, titular=ana)

           juan.suspender()
           cuenta.refresh_from_db()
           self.assertTrue(cuenta.activa)

       def test_reactivar_limpia_fecha(self):
           persona = crear_persona()
           persona.suspender()
           persona.reactivar()
           persona.refresh_from_db()
           self.assertTrue(persona.activo)
           self.assertIsNone(persona.fecha_suspension)
   ```

   > **Nota:** `27311234566` tiene dígito verificador correcto (`digito_verificador('2731123456')` da 6). Si cambia algún número, recalcularlo con esa función.

2. Ejecutar:

   ```bash
   ..\.venv\Scripts\python.exe manage.py test titulares -v 2
   ```

**Qué hay que notar:**

- **Test de regla de negocio:** `test_no_suspende_cuenta_compartida` es el caso más importante. Si falla, se pierden cuentas de otros titulares.
- **`refresh_from_db()`:** vuelve a leer la fila. Sin eso, el test mira el objeto en memoria, no la base.

---

## Paso 6: Tests de vista

**Trabajamos en:** `titulares/tests/test_vistas.py`.

1. Crear `titulares/tests/test_vistas.py`:

   ```python
   from django.test import TestCase
   from django.urls import reverse

   from titulares.models import PersonaFisica


   class BuscarTests(TestCase):
       def setUp(self):
           self.persona = PersonaFisica.objects.create(
               nombre='Juan', apellido='Pérez', dni='30123456',
               cuil='20301234563', edad=40)

       def test_busca_por_cuil_valido(self):
           respuesta = self.client.get(reverse('titulares_buscar'), {'q': '20301234563'})
           datos = respuesta.json()
           self.assertTrue(datos['encontrado'])
           self.assertEqual(datos['item']['id'], self.persona.pk)

       def test_cuil_con_digito_malo_da_error_sin_buscar(self):
           respuesta = self.client.get(reverse('titulares_buscar'), {'q': '20301234564'})
           datos = respuesta.json()
           self.assertFalse(datos['encontrado'])
           self.assertTrue(datos['error'])

       def test_no_busca_por_dni(self):
           respuesta = self.client.get(reverse('titulares_buscar'), {'q': '30123456'})
           self.assertTrue(respuesta.json()['error'])

       def test_suspender_solo_acepta_post(self):
           respuesta = self.client.get(reverse('titulares_suspender', args=[self.persona.pk]))
           self.assertEqual(respuesta.status_code, 405)
           self.persona.refresh_from_db()
           self.assertTrue(self.persona.activo)
   ```

2. Ejecutar:

   ```bash
   ..\.venv\Scripts\python.exe manage.py test titulares.tests.test_vistas -v 2
   ```

**Qué hay que notar:**

- **`self.client`:** simula el navegador. No hace falta `runserver`.
- **Probar el 405:** comprueba que la protección de `@require_POST` funciona.

---

## Paso 7: Usar IA para escribir tests

**Objetivo:** que la IA escriba el borrador y nosotros lo revisamos.

**Cómo pedirlo bien:**

1. **Dar el código real.** Pegar la función o el modelo, no describirlo de memoria.
2. **Dar el contexto.** Decir qué framework usamos (Django 6, `TestCase`), dónde va el archivo y cómo se ejecuta.
3. **Pedir casos concretos.** "Tests para validar CUIL: prefijo inválido, dígito malo, vacío, con guiones".
4. **Pedir que no inventen.** "Los CUIL de prueba deben tener dígito verificador correcto. Calculalos con esta función."
5. **Pedir que expliquen cada caso.** Así se ve si el test prueba lo que dice.

**Ejemplo de pedido:**

> Tengo esta función en `titulares/validadores.py` (pego código). Escribí tests con `SimpleTestCase` en `titulares/tests/test_validadores.py`. Cubrí: longitud, guiones, prefijo, dígito verificador, vacío. Cada CUIL válido de prueba tiene que tener dígito verificador correcto; calculalo con `digito_verificador` antes de usarlo.

**Qué hay que notar:**

- **Revisar siempre:** la IA puede escribir un test que pasa porque no prueba nada (por ejemplo, `assertTrue(True)`). Mirar cada `assert`.
- **Ejecutar:** si el test pasa sin cambiar el código, verificar que de verdad falle si se rompe la regla. Cambiar la validación a propósito y ver si el test se pone rojo.
- **No pegar secretos ni datos reales:** usar DNI y CUIL de prueba.

---

## Paso 8: Qué modelo usar

| Tarea | Modelo recomendado | Por qué |
|---|---|---|
| Escribir tests simples (validadores, formularios) | **Haiku 5.5** (`claude-haiku-5-5`) | Rápido y barato. Estos tests son repetitivos. |
| Escribir tests de vistas, admin y reglas de negocio | **Sonnet 5.5** (`claude-sonnet-5-5`) | Mejor para seguir el flujo entre modelo, formulario y vista. |
| Revisar si un test realmente prueba algo, o encontrar casos borde faltantes | **Opus 5.5** (`claude-opus-5-5`) | Razona mejor sobre lógica. Conviene usarlo poco y con código completo. |

> **Nota:** para el día a día, **Sonnet 5.5** es el punto medio: escribe bien tests de Django y cuesta menos que Opus.

**Qué hay que notar:**

- **Modelo barato para lo repetitivo:** Haiku sirve para el primer borrador de tests de validadores.
- **Modelo fuerte para lo que cuesta:** Opus sirve para auditar el conjunto de tests, no para escribir cada uno.

---

## Paso 9: Otros proveedores de IA

**Objetivo:** saber qué opciones existen además de Claude y cómo elegir según el caso. El método del Paso 7 (dar código real, contexto, casos concretos y pedir explicación) funciona igual con cualquier proveedor.

| Proveedor | Qué ofrece | Cuándo conviene | Cuidado |
|---|---|---|---|
| **Anthropic (Claude)** | Familia Claude 5: Haiku, Sonnet y Opus | Código, tests y revisión; buen seguimiento de instrucciones largas | Pago por uso de la API |
| **OpenAI** | Familia GPT, con modelos de distinto tamaño y precio | Buen soporte en casi todas las herramientas; comparar con Claude en el mismo test | Los nombres de modelo cambian seguido |
| **Google (Gemini)** | Familia Gemini, con modelos rápidos y económicos y otros de razonamiento | Contextos muy grandes: pegar varios archivos a la vez | Muchos modelos "preview" se retiran con poco aviso |
| **Mistral** | Modelos propios y de código, con API y opciones para ejecutar localmente | Alternativa europea y de costo moderado | Verificar límites de uso de la cuenta |
| **Ollama (local)** | Modelos abiertos que corren en tu máquina (ver Paso 10) | Privacidad, sin costo por uso, funciona sin internet | Requiere RAM y GPU; los modelos chicos rinden menos |

> **Importante:** los nombres exactos de modelo (por ejemplo `gpt-…` o `gemini-…`) cambian con frecuencia y las listas de terceros se contradicen. Antes de configurar uno, consultar la página oficial de modelos y precios del proveedor. Lo que no cambia: el precio se mide por millón de tokens de entrada y de salida, y los modelos más grandes cuestan más.

**Cómo elegir, en la práctica:**

1. **Mismo test, dos modelos:** pedir el mismo test a dos proveedores y comparar. Gana el que escribe asserts que realmente fallan si se rompe la regla (ver Paso 7).
2. **Costo:** para tests repetitivos, el modelo más chico del proveedor alcanza. Reservar el grande para revisión.
3. **Datos sensibles:** si el código tiene datos reales de personas, usar Ollama local o no enviar esos datos a ningún proveedor.

**Qué hay que notar:**

- **Una sola interfaz no significa lo mismo en todos:** OpenAI, Gemini y Claude tienen APIs distintas aunque las herramientas muestren una lista común.
- **Probar antes de confiar:** un modelo nuevo puede ser mejor en código y peor en seguimiento de instrucciones. Se evalúa con tests del propio proyecto.

---

## Paso 10: Modelos locales con Ollama en la red del laboratorio

**Objetivo:** correr modelos en una máquina y usarlos desde otras de la misma red local, sin enviar código a internet.

**Qué es Ollama:** un programa que descarga modelos abiertos y los sirve por una API HTTP en el puerto `11434`. Cualquier herramienta que hable con Ollama (Cline, Continue, Aider) puede usarlo.

### Casos de uso

1. **Tests sin internet:** en una máquina sin conexión, se generan borradores de tests de validadores (Paso 3) con un modelo local.
2. **Datos que no salen de la red:** el código del banco con datos de ejemplo realistas no se envía a terceros. Útil si la cátedra tiene restricciones de privacidad.
3. **Un servidor para toda la clase:** una máquina potente del laboratorio corre el modelo y los alumnos se conectan desde sus PCs. Así no hace falta que cada uno tenga GPU.
4. **Práctica sin costo por uso:** para ejercicios repetitivos, no se paga por token.

### Paso a paso: servidor en la red local

En la **máquina servidor** (Windows):

1. Instalar Ollama desde `ollama.com`.
2. Descargar un modelo de código (la lista está en `ollama.com/library`). Por ejemplo: `ollama pull qwen2.5-coder`. Elegir uno que entre en la RAM o la VRAM de la máquina.
3. Por defecto, Ollama escucha solo en `127.0.0.1:11434`, es decir, solo en esa misma PC. Para aceptar conexiones de la red, crear la variable de entorno de usuario `OLLAMA_HOST` con valor `0.0.0.0:11434` y reiniciar Ollama.
4. En el firewall de Windows, permitir el puerto `11434` **solo en el perfil de red privada**. Nunca en redes públicas.

En una **máquina cliente** de la misma red:

```bash
curl http://IP_DEL_SERVIDOR:11434/api/tags
```

Si responde con la lista de modelos en JSON, la conexión funciona. Reemplazar `IP_DEL_SERVIDOR` por la IP que muestra `ipconfig` en la máquina servidor.

### Seguridad: lo que hay que cuidar

- **Ollama no tiene contraseña por defecto.** Cualquier equipo que llegue al puerto puede usar el modelo y consumir recursos. Por eso se abre solo en la red privada del laboratorio.
- **Nunca exponer el puerto a internet** (no hacer port forwarding en el router).
- **Si hace falta autenticación,** poner delante un proxy inverso (Nginx, Caddy) con usuario y contraseña. La documentación de Ollama sugiere este enfoque.
- **Cerrar el servidor** al terminar la clase si no se usa.

### Conectar Cline a Ollama

En Cline: elegir el proveedor **Ollama**, escribir la URL base `http://IP_DEL_SERVIDOR:11434` y el nombre del modelo tal como aparece en `/api/tags`.

**Qué hay que notar:**

- **Modelos locales rinden menos:** un modelo de 7 000 millones de parámetros escribe tests simples bien, pero se equivoca más en reglas de negocio. Usar el Paso 7 para revisar cada `assert`.
- **Variable de entorno en el cliente:** la misma variable `OLLAMA_HOST` le dice al comando `ollama` qué servidor consultar (`OLLAMA_HOST=IP:11434 ollama list`).
- **Verificar en la documentación oficial:** la forma de configurar el servidor puede cambiar entre versiones de Ollama.

---

## Paso 11: Herramientas para trabajar con varios agentes

**Pregunta frecuente:** ¿conviene Cline o otra aplicación para usar varios tipos de agentes?

Un **agente** es un modelo que, además de responder, puede leer archivos, ejecutar comandos y editar el proyecto. Las herramientas se diferencian por dónde viven y cuánto trabajan solas.

| Herramienta | Dónde corre | Proveedores | Estilo | Ideal para |
|---|---|---|---|---|
| **Cline** | Extensión de VS Code | Muchos: Claude, OpenAI, Gemini, Ollama y otros. Soporta MCP | Pide aprobación antes de cada acción | Trabajar con varios proveedores y aprobar cada cambio |
| **Continue** | VS Code y JetBrains | Muchos, incluido Ollama | Asistente dentro del editor | Autocompletado y chat con modelos propios |
| **Aider** | Terminal | Muchos, incluido Ollama | Trabaja con git: cada cambio es un commit | Quien se siente cómodo en terminal y quiere historial limpio |
| **OpenHands** | Entorno propio, con sandbox | Muchos | Autónomo: ejecuta varios pasos sin pedir permiso en cada uno | Tareas largas y aisladas; requiere más configuración |

**Recomendación para la materia:** **Cline**. Razones:

1. Permite cambiar de proveedor sin cambiar de herramienta: se puede comparar Claude, OpenAI y Ollama sobre el mismo test.
2. Pide aprobación de cada cambio, así el alumno ve qué hace el agente antes de que lo haga.
3. Corre dentro de VS Code, que ya usan en el curso.
4. Soporta MCP, que sirve para conectar herramientas externas más adelante.

**Cuándo elegir otra:**

- Si el trabajo es solo en terminal y con git: **Aider**.
- Si se quiere autocompletado en JetBrains: **Continue**.
- Si se quiere dejar tareas largas corriendo sin supervisión, en un entorno aislado: **OpenHands**, con cuidado porque ejecuta comandos solo.

> **Nota:** las funciones y la lista de proveedores de estas herramientas cambian entre versiones. Confirmar en el sitio oficial de cada una antes de configurarla.

**Qué hay que notar:**

- **Aprobación manual:** en cualquier herramienta, revisar los comandos que el agente quiere ejecutar. Un agente autónomo puede borrar archivos si la instrucción es ambigua.
- **Una clave por proveedor:** cada proveedor cobra por separado. Revisar el límite de gasto en la cuenta.

---

## Paso 12: Verificación final

**Trabajamos en:** la carpeta que contiene `manage.py`.

1. Ejecutar todos los tests:

   ```bash
   ..\.venv\Scripts\python.exe manage.py test -v 2
   ```

2. Revisar que todos pasen. Si alguno falla, leer el mensaje antes de cambiar el código: la causa suele ser un número de prueba con dígito incorrecto.

**Qué hay que notar:**

- **Tests rojos son información:** un test que falla por una regla nueva indica que hay que actualizar el test, o que se rompió algo.

---

## Resumen

| Concepto | Dónde |
|---|---|
| Tests del validador | `titulares/tests/test_validadores.py` |
| Tests del formulario | `titulares/tests/test_forms.py` |
| Tests de suspensión | `titulares/tests/test_modelos.py` |
| Tests de vistas | `titulares/tests/test_vistas.py` |
| Ejecutar todo | `manage.py test` |
| Modelo para tests simples | Haiku 5.5 |
| Modelo para tests de reglas | Sonnet 5.5 |
| Modelo para revisar | Opus 5.5 |
| Otros proveedores | Paso 9 (verificar nombres de modelo en la página oficial) |
| Modelos locales en red | Paso 10 (Ollama, con `OLLAMA_HOST` y firewall) |
| Herramienta para varios agentes | Paso 11 (recomendado: Cline) |
