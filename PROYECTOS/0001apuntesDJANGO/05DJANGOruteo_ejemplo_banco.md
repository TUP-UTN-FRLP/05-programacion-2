# Guía: Ruteo en Django

Proyecto: **BANCO**
Apps: `cuentas`, `titulares` y `geografica`

En esta guía vamos a conectar URLs con vistas. Empezamos con un "Hola mundo" en el proyecto, seguimos con una app mediante `include()`, y terminamos con HTML, enlaces y `render()`. Cada paso agrega una pieza sobre la anterior.

> Todo se hace dentro de la carpeta que contiene `manage.py`. En este proyecto es `banco\banco`.

---

## Qué vamos a hacer

1. Mostrar "Hola mundo" en la raíz del proyecto.
2. Mostrar "Hola mundo" en `cuentas` usando `include()`.
3. Dar la bienvenida y distribuir las secciones del Banco.
4. Observar las peticiones en la consola.
5. Mostrar HTML y navegar con enlaces.
6. Mostrar un nombre con `render()`.

---

## Conceptos clave

- **URL:** dirección que escribe el usuario. Django la compara con las rutas de `urlpatterns`.
- **`urls.py`:** tabla de rutas. Cada `path()` asocia una ruta con una vista.
- **Vista:** función que recibe `request` y devuelve una respuesta.
- **`include()`:** delega una parte de la URL a otro `urls.py` (por ejemplo, el de una app).
- **`HttpResponse`:** respuesta con contenido directo, escrito en la vista.
- **`render()`:** respuesta que combina una plantilla con datos (contexto).

---

## Paso 1: Hola mundo en el proyecto

**Objetivo:** relacionar una URL con una vista y su respuesta.

**Trabajamos en:** `banco/settings.py`, `banco/urls.py` y `banco/views.py`.

1. En `banco/settings.py`, localizar la configuración existente:

   ```python
   ROOT_URLCONF = 'banco.urls'
   ```

   Indica qué archivo de rutas consulta Django al recibir una petición.

2. Agregar en `banco/views.py`:

   ```python
   from django.http import HttpResponse


   def inicio(request):
       return HttpResponse("Hola mundo", content_type="text/plain; charset=utf-8")
   ```

   > **Nota:** `content_type` indica el tipo MIME del contenido. `text/plain` significa texto plano, sin interpretar etiquetas HTML. `charset=utf-8` indica la codificación de caracteres y permite representar tildes y otros caracteres.

3. En `banco/urls.py`, agregar el import y esta ruta dentro de `urlpatterns`. Conservar el import de `path` y la ruta `admin/` existentes:

   ```python
   from . import views

   # Dentro de urlpatterns:
   path("", views.inicio, name="banco_inicio"),
   ```

   > **Nota:** en `path("", views.inicio, name="banco_inicio")` hay tres parámetros:
   >
   > | Parámetro | Qué hace |
   > |---|---|
   > | `""` | Cadena de ruta entre comillas. Vacía representa la raíz `/`. |
   > | `views.inicio` | Referencia a la función `inicio` del módulo `views`, sin paréntesis. Django la llama al recibir la petición. |
   > | `name="banco_inicio"` | Identificador simbólico para referenciar esta ruta sin escribir su URL. No cambia la dirección del navegador. |

4. Desde la carpeta que contiene `manage.py`, ejecutar:

   ```bash
   python manage.py runserver
   ```

5. Abrir `http://127.0.0.1:8000/` y comprobar que aparece "Hola mundo" en lugar de la pantalla del cohete de Django.

**Qué hay que notar:**

- **`ROOT_URLCONF`:** es el punto de entrada del ruteo. Si apunta a otro archivo, Django busca las rutas ahí.
- **`views.inicio` sin paréntesis:** se pasa la función, no su resultado. Con paréntesis Django ejecutaría la función al cargar el archivo.
- **Recorrido de la petición:** `settings.py` (`ROOT_URLCONF`) → `banco/urls.py` reconoce la ruta vacía → llama a `inicio` de `banco/views.py` → `HttpResponse` devuelve la respuesta. `request` contiene los datos de la petición.

---

## Paso 2: Hola mundo en cuentas

**Objetivo:** delegar una parte de la URL a una app.

**Trabajamos en:** `cuentas/views.py`, `cuentas/urls.py` y `banco/urls.py`.

1. Agregar en `cuentas/views.py`:

   ```python
   from django.http import HttpResponse


   def inicio(request):
       return HttpResponse("Hola mundo", content_type="text/plain; charset=utf-8")
   ```

2. En `cuentas/urls.py`, reemplazar el contenido por este bloque:

   ```python
   from django.urls import path
   from . import views


   urlpatterns = [
       path("", views.inicio, name="cuentas_inicio"),
   ]
   ```

3. En `banco/urls.py`, incorporar `include` al import de `django.urls` y agregar esta entrada a la lista `urlpatterns` existente:

   ```python
   from django.urls import include, path

   # Dentro de urlpatterns:
   path("cuentas/", include("cuentas.urls")),
   ```

   > **Nota:** `include("cuentas.urls")` delega el ruteo al `urls.py` de la app `cuentas`. Django consume el prefijo `"cuentas/"` y entrega el resto de la ruta a esa app. Para `/cuentas/` el resto es `""`. `cuentas/urls.py` conecta ese resto con su vista. Conservar `admin/` en `banco/urls.py`: el admin se enruta desde el proyecto.

4. Desde la carpeta que contiene `manage.py`, ejecutar:

   ```bash
   python manage.py runserver
   ```

5. Abrir `http://127.0.0.1:8000/cuentas/` y comprobar que aparece "Hola mundo".

**Qué hay que notar:**

- **Prefijo:** el proyecto decide el prefijo (`cuentas/`); la app decide lo que sigue.
- **Mismo nombre de vista en dos apps:** `inicio` existe en `banco/views.py` y en `cuentas/views.py`. No se pisan porque cada una vive en su módulo y se referencia como `views.inicio` dentro de su `urls.py`.
- **Recorrido de la petición:** `banco/urls.py` reconoce `cuentas/` → `include` entrega el resto (`""`) a `cuentas/urls.py` → llama a `inicio` de `cuentas/views.py` → `HttpResponse` devuelve la respuesta.

---

## Paso 3: bienvenida y distribución de las secciones

**Objetivo:** distinguir las rutas del proyecto de las rutas de cada app.

> **Nota:** las rutas y vistas de `geografica` se incluyen solo para practicar. En el proyecto final se expondrán vistas de cuentas y titulares, sin una sección geográfica.

**Trabajamos en:** `banco/views.py`, `banco/urls.py`, `titulares/` y `geografica/`.

1. Agregar en `banco/views.py` (crear el archivo si hace falta):

   ```python
   from django.http import HttpResponse


   def inicio(request):
       return HttpResponse(
           "Bienvenidos al Banco", content_type="text/plain; charset=utf-8"
       )
   ```

2. En `banco/urls.py`, agregar este import:

   ```python
   from . import views
   ```

   Dentro de `urlpatterns`, agregar las siguientes rutas. Si ya existe una ruta para `""`, reemplazarla por `inicio`. Conservar `cuentas/` del paso 2:

   ```python
   path("", views.inicio, name="banco_inicio"),
   path("titulares/", include("titulares.urls")),
   path("geografica/", include("geografica.urls")),
   ```

3. Agregar en `titulares/views.py`:

   ```python
   from django.http import HttpResponse


   def inicio(request):
       return HttpResponse(
           "Titulares del Banco", content_type="text/plain; charset=utf-8"
       )
   ```

4. Reemplazar `titulares/urls.py` por:

   ```python
   from django.urls import path
   from . import views


   urlpatterns = [
       path("", views.inicio, name="titulares_inicio"),
   ]
   ```

5. Agregar en `geografica/views.py`:

   ```python
   from django.http import HttpResponse


   def inicio(request):
       return HttpResponse(
           "Geográfica del Banco", content_type="text/plain; charset=utf-8"
       )
   ```

6. Reemplazar `geografica/urls.py` por:

   ```python
   from django.urls import path
   from . import views


   urlpatterns = [
       path("", views.inicio, name="geografica_inicio"),
   ]
   ```

7. Guardar y visitar:

   | URL | Respuesta esperada |
   |---|---|
   | `http://127.0.0.1:8000/` | Bienvenidos al Banco |
   | `http://127.0.0.1:8000/cuentas/` | Hola mundo |
   | `http://127.0.0.1:8000/titulares/` | Titulares del Banco |
   | `http://127.0.0.1:8000/geografica/` | Geográfica del Banco |

**Qué hay que notar:**

- **Reparto de responsabilidades:** el proyecto define los prefijos; cada app resuelve su parte restante.
- **No repetir el prefijo:** no se escriben `titulares/` ni `geografica/` dentro de las rutas internas de las apps.
- **Barra inicial:** en `path` se escribe sin barra inicial (`"cuentas/"`); en el navegador, con barra (`/cuentas/`).

---

## Paso 4: observar las peticiones en la consola

**Objetivo:** reconocer el método, la ruta solicitada y el resultado.

1. Con `runserver` abierto, visitar `/cuentas/` y después `/no-existe/`. Buscar estas líneas en la consola (fecha y tamaño varían):

   ```
   "GET /cuentas/ HTTP/1.1" 200 ...
   "GET /no-existe/ HTTP/1.1" 404 ...
   ```

2. Probar también `/titulares/` y `/geografica/` y localizar sus respuestas `200`.

**Qué hay que notar:**

- **`GET`:** método que solicita un recurso. Escribir una URL en la barra del navegador envía `GET`.
- **`200`:** la ruta existe y la vista respondió con éxito.
- **`404`:** ninguna ruta coincide con la URL pedida.
- **`runserver`:** es un servidor para desarrollo; no se usa en producción.

---

## Paso 5: HTML y navegación con enlaces

**Objetivo:** cambiar el contenido de la respuesta conservando el ruteo.

1. En `banco/views.py`, reemplazar solamente `inicio`. Conservar el import de `HttpResponse`:

   ```python
   def inicio(request):
       return HttpResponse("""<!doctype html>
   <html lang="es">
   <head><meta charset="utf-8"><title>Banco</title></head>
   <body>
       <h1>Bienvenidos al Banco</h1>
       <p>Elegí una sección.</p>
       <a href="/cuentas/">Cuenta</a>
       <a href="/titulares/">Titulares</a>
       <a href="/geografica/">Geográfica</a>
   </body>
   </html>""", content_type="text/html; charset=utf-8")
   ```

   Etiquetas usadas:

   | Etiqueta | Qué significa |
   |---|---|
   | `<!doctype html>` | Declara que el documento usa HTML moderno. |
   | `<html lang="es">` | Contiene el documento e indica que su idioma es español. |
   | `<head>` | Reúne los metadatos de la página. |
   | `<meta charset="utf-8">` | Indica la codificación de caracteres del documento. |
   | `<title>` | Define el título que aparece en la pestaña del navegador. |
   | `<body>` | Contiene el contenido visible de la página. |
   | `<h1>` | Es el encabezado principal. |
   | `<p>` | Es un párrafo. |
   | `<a>` | Es un enlace. |
   | `href` | Indica el destino del enlace. |

2. Abrir `http://127.0.0.1:8000/` y probar los tres enlaces. Deben mostrar las respuestas del paso 3. Volver con el botón Atrás del navegador.

3. Sin modificar `urls.py`, cambiar el párrafo de bienvenida, guardar y recargar.

**Qué hay que notar:**

- **`content_type="text/html"`:** le indica al navegador que debe interpretar las etiquetas. Con `text/plain` mostraría el HTML como texto.
- **Rutas de los enlaces:** `/cuentas/`, `/titulares/` y `/geografica/` son direcciones desde la raíz del sitio. El navegador conserva el protocolo, el host y el puerto (por ejemplo, `http://127.0.0.1:8000`) y cambia la ruta. Django la resuelve con `urls.py`. No son rutas a archivos Python.
- **Comillas triples:** permiten escribir una cadena de varias líneas.

---

## Paso 6: mostrar un nombre con `render()`

**Significado:** renderizar es producir el HTML final combinando una plantilla con los datos que recibe.

**Objetivo:** reconocer otra forma de construir la respuesta de una vista.

1. Agregar en `cuentas/views.py` (sin borrar `inicio`):

   ```python
   from django.shortcuts import render


   def saludo(request):
       return render(request, "cuentas/saludo.html", {"nombre": "Ana"})
   ```

   En `render(request, "cuentas/saludo.html", {"nombre": "Ana"})`:

   | Parte | Qué es |
   |---|---|
   | `request` | La petición recibida por la vista. |
   | `"cuentas/saludo.html"` | Ruta de la plantilla, relativa a los directorios de templates configurados. |
   | `{"nombre": "Ana"}` | Diccionario de contexto. Sus claves son nombres de variables y sus valores son los datos. Aquí `{{ nombre }}` se reemplaza por `Ana`. |

   `render` devuelve un `HttpResponse` con el HTML resultante.

2. En `cuentas/urls.py`, agregar dentro de `urlpatterns`:

   ```python
   path("saludo/", views.saludo, name="cuentas_saludo"),
   ```

3. Crear `cuentas/templates/cuentas/saludo.html` con este contenido:

   ```html
   <!doctype html>
   <html lang="es">
   <head><meta charset="utf-8"><title>Saludo</title></head>
   <body><h1>Hola, {{ nombre }}</h1></body>
   </html>
   ```

4. Abrir `http://127.0.0.1:8000/cuentas/saludo/`: debe mostrar "Hola, Ana". Cambiar "Ana" por otro nombre en la vista y recargar. La ruta no cambia.

**Qué hay que notar:**

- **`render` importa desde `django.shortcuts`:** es una función auxiliar de Django, no una palabra incorporada de Python.
- **`HttpResponse` vs. `render`:** `HttpResponse` recibe directamente el contenido de la respuesta. `render` carga una plantilla, incorpora el contexto (aquí, `nombre`) y devuelve un `HttpResponse` con el HTML resultante.
- **Ruta de la plantilla:** la configuración del Banco permite buscar templates dentro de cada app (`APP_DIRS`), por eso no hace falta tocar `settings.py`.
- **Recorrido de la petición:** `banco/urls.py` → `cuentas/urls.py` → `saludo` → plantilla → respuesta.

---

## Resumen

| Concepto | Dónde se usa | Para qué |
|---|---|---|
| `ROOT_URLCONF` | `settings.py` | Indicar el archivo de rutas principal |
| `path()` | `urls.py` | Asociar una ruta con una vista |
| `include()` | `banco/urls.py` | Delegar una parte de la URL a una app |
| `name=` | `path()` | Identificar una ruta por nombre |
| `HttpResponse` | `views.py` | Devolver contenido escrito en la vista |
| `content_type` | `HttpResponse` / `render` | Indicar si el contenido es texto plano o HTML |
| `render()` | `views.py` | Combinar plantilla y datos |
| Código de estado | Consola | `200` éxito, `404` ruta inexistente |

En la próxima clase vamos a usar estas rutas para mostrar datos reales de la base.
