# Guía: Bootstrap, carrusel, iconos e imágenes en los templates

Proyecto: **BANCO UTN-FINTECH**

Esta guía continúa el apunte 06. En el 06 armamos el esqueleto (`base.html`) con CSS propio y colores fijos. Acá lo mejoramos: usamos **Bootstrap** para el diseño, agregamos un **header** con logo y redes sociales, un **carrusel** de aplicaciones, una **barra de navegación** con botones, **cards** con imágenes generadas con IA y **iconos**.

> Todo se hace dentro de la carpeta que contiene `manage.py`, es decir `banco\banco`.

---

## Esquema de trabajo

1. Entender qué hizo el apunte 06 (base común, `{% extends %}`, `{% block %}`, `render()`, `{% url %}`).
2. Instalar y activar las herramientas: Bootstrap, carpeta `static`, Canva (imágenes) y una herramienta de IA (imágenes), y una biblioteca de iconos.
3. Preparar las imágenes: generarlas, exportarlas en alta resolución y guardarlas en `static/img/`.
4. Reemplazar el `base.html` del 06 por una versión con Bootstrap.
5. Armar el header, el carrusel y la barra de navegación.
6. Actualizar las cards de `inicio.html`.
7. Probar en el navegador y en pantalla chica (celular).

---

## Repaso del apunte 06

| Concepto | Qué hace |
|---|---|
| `DIRS` en `settings.py` | Le dice a Django dónde están los templates (`templates/`). |
| `base.html` | Esqueleto común: header, nav, main y footer. |
| `{% extends 'base.html' %}` | La página hija hereda el esqueleto. |
| `{% block contenido %}` | Hueco donde cada página pone su contenido. |
| `{{ titulo }}` | Variable que llega desde la vista en el contexto de `render()`. |
| `{% url 'nombre' %}` | Genera el link a partir del `name=` de la ruta. |

En el 06 el estilo estaba escrito a mano con `<style>`. En esta guía el estilo sale de **Bootstrap** (clases como `container`, `btn`, `card`, `row`, `col-md-4`) y de un archivo propio `static/css/estilos.css` para los detalles.

---

## Paso 1: herramientas que vamos a usar

| Herramienta | Para qué | Cómo se usa en el proyecto |
|---|---|---|
| **Bootstrap 5.3.3** | Grilla, botones, cards, carrusel, navbar | Se carga por CDN en `base.html`. |
| **Carpeta `static/`** | CSS, JS e imágenes del sitio | Se llama con `{% static 'ruta' %}`. |
| **Canva** | Diseño y exportación de imágenes | Crear diseño, insertar imagen, exportar PNG. |
| **Herramienta de IA para imágenes** | Generar fotos realistas | Generar la imagen a partir de un prompt. |
| **Bootstrap Icons** | Iconos del header y del sitio | Se carga por CDN en `base.html`. |

### 1.1. Bootstrap (CDN)

No hace falta instalar nada en la PC: el navegador descarga Bootstrap desde internet. Se pone en el `<head>` de `base.html`:

```html
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
```

Y antes de cerrar `</body>`, el JavaScript (necesario para el carrusel y el menú colapsable):

```html
<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
```

> Verificar: abrir la página y ver que los botones tienen color y los contenedores tienen margen. Si no se ve nada de estilo, revisar la consola del navegador (F12) por errores de red.

**Alternativa con paquete Python** (opcional, no es necesaria para la clase): `pip install django-bootstrap5`. Después se carga con `{% load django_bootstrap5 %}`. Para esta guía usamos el CDN porque es más simple.

### 1.2. Carpeta `static/`

Estructura que usamos:

```
banco/                       ← carpeta que contiene manage.py
├── static/
│   ├── css/
│   │   └── estilos.css      ← estilos propios, complementan Bootstrap
│   ├── js/
│   │   └── main.js          ← scripts generales del sitio
│   └── img/
│       ├── logo.png
│       ├── favicon.ico
│       ├── cuentas-ia.png
│       ├── titulares-ia.png
│       └── geografica-ia.png
└── templates/
```

En PowerShell, desde `banco\banco`:

```powershell
mkdir static\css, static\js, static\img
New-Item static\css\estilos.css, static\js\main.js -ItemType File
```

Uso en las plantillas (siempre con `{% load static %}` al principio):

```html
{% load static %}
<link rel="stylesheet" href="{% static 'css/estilos.css' %}">
<img src="{% static 'img/logo.png' %}" alt="Logo BANCO UTN-FINTECH">
```

> Regla: los nombres de archivo **sin espacios y sin tildes** (`cuentas-ia.png`, no `Cuentas IA.png`). Evita problemas de rutas.

### 1.3. Canva (para diseñar y exportar imágenes)

**Instalación:** no se instala. Se usa en el navegador: <https://www.canva.com>. Iniciar sesión con la cuenta del alumno.

**Cómo usarla para las imágenes:**

1. Crear un diseño nuevo con formato **Presentación (16:9)** o un tamaño personalizado de 1920 × 1080.
2. Quitar los elementos de la plantilla si trae textos o imágenes.
3. Insertar la imagen generada (o buscar una en "Elementos" / "Fotos").
4. Exportar: **Compartir → Descargar → PNG**, con la mayor calidad disponible.
5. Guardar el archivo en `static/img/` con nombre sin espacios.

> Consejo: borrar los diseños temporales que no sirvan. Canva guarda todo en la cuenta.

### 1.4. Herramientas de IA para generar imágenes

No hay que instalar nada: son sitios web. Ejemplos de páginas para probar (verificar que sigan disponibles y si piden cuenta o tienen plan gratuito):

| Página | Qué ofrece |
|---|---|
| Canva (función "Generar imagen" o "Texto a imagen") | Generación integrada con el diseño. Ideal para este proyecto porque el diseño y la exportación ya están en el mismo lugar. |
| Microsoft Designer / Bing Image Creator | Generación gratuita con cuenta de Microsoft. |
| Adobe Firefly | Generación con licencia de uso comercial. |
| Leonardo.ai | Generación con varios modelos y estilos. |

**Cómo pedir una buena imagen (prompt):** describir sujeto, lugar, estilo, luz y formato. Ejemplo para el carrusel de Cuentas:

> Fotografía realista de una tarjeta bancaria azul y un celular con una app bancaria sobre una mesa de madera, luz natural suave, fondo desenfocado, estilo fotografía de producto, formato horizontal 16:9, alta resolución.

Ejemplo para Titulares:

> Fotografía realista de una asesora bancaria sonriente atendiendo a un cliente en un escritorio moderno, luz cálida, estilo corporativo, formato horizontal 16:9, alta resolución.

Ejemplo para Geografía:

> Mapa estilizado de la República Argentina en tonos azules sobre fondo claro, con provincias marcadas, estilo ilustración minimalista, formato horizontal 16:9.

**Regla para la clase:** la imagen tiene que ser **horizontal (16:9)** y de al menos **1920 × 1080**. Las miniaturas de 200 px se ven borrosas en el carrusel.

### 1.5. Iconos

**Bootstrap Icons** (es la opción habitual con Bootstrap y se integra con sus clases)

- Página para buscar iconos: <https://icons.getbootstrap.com>
- Instalación por CDN, en el `<head>` de `base.html`:

```html
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css">
```

- Uso:

```html
<i class="bi bi-whatsapp"></i>
<i class="bi bi-credit-card"></i>
```

**Alternativa:** SVG copiado a mano desde la página del icono, pegado en el HTML. No depende de un CDN y el color se cambia con `currentColor`. No la usamos en el proyecto para mantener un solo sistema de iconos.

**Otras páginas de iconos:** Font Awesome (<https://fontawesome.com>), Lucide (<https://lucide.dev>), Heroicons (<https://heroicons.com>). Verificar la licencia antes de usar un icono en un trabajo.

---

## Paso 2: preparar las imágenes

1. Generar la imagen con la herramienta de IA (sección 1.4).
2. Llevarla a Canva si hace falta recortarla a 16:9 o agregar un título.
3. Exportar en PNG, 1920 × 1080.
4. Guardar en `static/img/` con los nombres:
   - `cuentas-ia.png`
   - `titulares-ia.png`
   - `geografica-ia.png`
5. Verificar en la carpeta que el tamaño sea el correcto (propiedades del archivo → Detalles).

> Si las imágenes originales siguen en `static/img/` con nombres como `cuentas.png` (199 × 149), se pueden dejar como respaldo. Los templates nuevos usan los archivos `-ia.png`.

---

## Paso 3: `base.html` con Bootstrap

Archivo `templates/base.html`. Reemplaza al del 06. Estructura: header, carrusel, nav, main, footer.

```html
{% load static %}
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>BANCO UTN-FINTECH - {% block titulo_pagina %}{% endblock %}</title>

    <link rel="icon" href="{% static 'img/favicon.ico' %}">
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css">
    <link rel="stylesheet" href="{% static 'css/estilos.css' %}">
</head>
<body class="bg-light d-flex flex-column min-vh-100">

    <!-- HEADER: logo, botón Gestionar y redes sociales (enlaces de fantasía) -->
    <header class="site-header bg-white border-bottom">
        <div class="container d-flex flex-wrap align-items-center justify-content-between gap-3 py-2">
            <a class="site-brand d-flex align-items-center text-decoration-none" href="{% url 'banco_inicio' %}">
                <img src="{% static 'img/logo.png' %}" alt="Logo BANCO UTN-FINTECH" width="44" height="44" class="me-2">
                <span class="site-brand-title">BANCO UTN-FINTECH</span>
            </a>

            <div class="d-flex align-items-center gap-3">
                <a href="{% url 'admin:index' %}" class="btn btn-outline-primary btn-sm">Gestionar</a>

                <ul class="list-unstyled d-flex align-items-center gap-2 mb-0 redes">
                    <li><a href="#" class="red-social" aria-label="WhatsApp" title="WhatsApp"><i class="bi bi-whatsapp"></i></a></li>
                    <li><a href="#" class="red-social" aria-label="Instagram" title="Instagram"><i class="bi bi-instagram"></i></a></li>
                    <li><a href="#" class="red-social" aria-label="Telegram" title="Telegram"><i class="bi bi-telegram"></i></a></li>
                    <li><a href="#" class="red-social" aria-label="Correo electrónico" title="Correo electrónico"><i class="bi bi-envelope"></i></a></li>
                </ul>
            </div>
        </div>
    </header>

    <!-- CARRUSEL: la imagen es el enlace a cada aplicación -->
    <div class="container mt-4">
        <div id="carruselApps" class="carousel slide carrusel-apps rounded-3 overflow-hidden shadow-sm" data-bs-ride="carousel">
            <div class="carousel-indicators">
                <button type="button" data-bs-target="#carruselApps" data-bs-slide-to="0" class="active" aria-current="true" aria-label="Cuentas"></button>
                <button type="button" data-bs-target="#carruselApps" data-bs-slide-to="1" aria-label="Titulares"></button>
                <button type="button" data-bs-target="#carruselApps" data-bs-slide-to="2" aria-label="Geografía"></button>
            </div>

            <div class="carousel-inner">
                <div class="carousel-item active">
                    <a href="{% url 'cuentas_inicio' %}" class="d-block">
                        <img src="{% static 'img/cuentas-ia.png' %}" class="d-block w-100" alt="Ir a Cuentas: tarjeta y celular">
                    </a>
                    <div class="carousel-caption d-none d-md-block">
                        <h5>Cuentas</h5>
                        <p>Consulta tus cuentas y saldos.</p>
                    </div>
                </div>
                <div class="carousel-item">
                    <a href="{% url 'titulares_inicio' %}" class="d-block">
                        <img src="{% static 'img/titulares-ia.png' %}" class="d-block w-100" alt="Ir a Titulares: asesora atendiendo a un cliente">
                    </a>
                    <div class="carousel-caption d-none d-md-block">
                        <h5>Titulares</h5>
                        <p>Administra los titulares de las cuentas.</p>
                    </div>
                </div>
                <div class="carousel-item">
                    <a href="{% url 'geografica_inicio' %}" class="d-block">
                        <img src="{% static 'img/geografica-ia.png' %}" class="d-block w-100" alt="Ir a Geografía: mapa de Argentina">
                    </a>
                    <div class="carousel-caption d-none d-md-block">
                        <h5>Geografía</h5>
                        <p>Provincias, departamentos y localidades.</p>
                    </div>
                </div>
            </div>

            <button class="carousel-control-prev" type="button" data-bs-target="#carruselApps" data-bs-slide="prev">
                <span class="carousel-control-prev-icon" aria-hidden="true"></span>
                <span class="visually-hidden">Anterior</span>
            </button>
            <button class="carousel-control-next" type="button" data-bs-target="#carruselApps" data-bs-slide="next">
                <span class="carousel-control-next-icon" aria-hidden="true"></span>
                <span class="visually-hidden">Siguiente</span>
            </button>
        </div>
    </div>

    <!-- NAV: botones de navegación -->
    <nav class="site-nav bg-primary shadow-sm mt-4">
        <div class="container d-flex flex-wrap justify-content-center gap-2 py-2">
            <a class="btn btn-outline-light btn-sm" href="{% url 'banco_inicio' %}">Inicio</a>
            <a class="btn btn-outline-light btn-sm" href="{% url 'cuentas_inicio' %}">Cuentas</a>
            <a class="btn btn-outline-light btn-sm" href="{% url 'titulares_inicio' %}">Titulares</a>
            <a class="btn btn-outline-light btn-sm" href="{% url 'geografica_inicio' %}">Geografía</a>
        </div>
    </nav>

    <main class="container py-4 flex-grow-1">
        {% block contenido %}{% endblock %}
    </main>

    <footer class="bg-dark text-white text-center py-3">
        <small>BANCO UTN-FINTECH - Clase de templates</small>
    </footer>

    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
    <script src="{% static 'js/main.js' %}"></script>
    {% block js %}{% endblock %}
</body>
</html>
```

**Qué hay que notar:**

- `class="container"` centra el contenido y le pone margen lateral. Es la base de la grilla de Bootstrap.
- `d-flex`, `align-items-center`, `justify-content-between` y `gap-*` son utilidades de Bootstrap para acomodar elementos sin escribir CSS.
- `d-none d-md-block` oculta el texto del carrusel en celulares y lo muestra desde tablets.
- `{% block js %}` permite que una página agregue su propio JavaScript.

---

## Paso 4: CSS propio (`static/css/estilos.css`)

Bootstrap resuelve casi todo. El archivo propio solo tiene los ajustes específicos del proyecto:

```css
/* Portada */
.hero {
    background: linear-gradient(135deg, #0d6efd 0%, #0dcaf0 100%);
    color: #ffffff;
    border-radius: 1rem;
}
.hero-img {
    max-height: 280px;
    object-fit: cover;
}

/* Tarjetas con efecto al pasar el mouse */
.tarjeta-banco {
    transition: transform 0.2s ease, box-shadow 0.2s ease;
}
.tarjeta-banco:hover {
    transform: translateY(-4px);
    box-shadow: 0 0.5rem 1rem rgba(0, 0, 0, 0.15);
}

/* Header */
.site-brand-title {
    font-weight: 700;
    font-size: 1.1rem;
    color: #0d6efd;
    letter-spacing: 0.02em;
}
.red-social {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 34px;
    height: 34px;
    border-radius: 50%;
    color: #0d6efd;
    border: 1px solid #0d6efd;
    transition: background-color 0.2s ease, color 0.2s ease;
}
.red-social:hover,
.red-social:focus {
    background-color: #0d6efd;
    color: #ffffff;
}

/* Carrusel */
.carrusel-apps .carousel-item img {
    height: 300px;
    object-fit: cover;
}
.carrusel-apps .carousel-caption {
    background: none;
    padding: 0;
    bottom: 3.5rem;
    text-shadow: 0 2px 8px rgba(0, 0, 0, 0.7);
}
.carrusel-apps .carousel-caption h5 {
    font-weight: 700;
}

/* Nav */
.site-nav {
    border-top: 1px solid rgba(255, 255, 255, 0.15);
}
.site-nav .btn {
    min-width: 110px;
}

/* Cards */
.card-img-top {
    height: 180px;
    object-fit: cover;
}

/* Celulares: carrusel más bajo */
@media (max-width: 575.98px) {
    .carrusel-apps .carousel-item img {
        height: 200px;
    }
}
```

> `object-fit: cover` recorta la imagen para llenar el espacio sin deformarla. Sin esa línea, la imagen se estira.

---

## Paso 5: `inicio.html` con cards e imágenes

Archivo `templates/inicio.html`. Hero, luego la grilla de cards con `row` y `col-md-4`.

```html
{% extends 'base.html' %}
{% load static %}

{% block titulo_pagina %}Inicio{% endblock %}

{% block contenido %}

    <section class="hero p-4 p-md-5 mb-4 d-flex flex-column flex-md-row align-items-center gap-4">
        <div class="flex-grow-1">
            <h1 class="display-5 fw-bold">Bienvenido a<br>BANCO UTN-FINTECH</h1>
            <p class="lead">{{ titulo }}. Tu banco digital, simple y seguro.</p>
        </div>
        <img src="{% static 'img/hero-banco.png' %}"
             alt="Interior moderno de una sucursal de BANCO UTN-FINTECH"
             class="img-fluid rounded-3 hero-img">
    </section>

    <div class="row g-4">

        <div class="col-md-4">
            <div class="card h-100 tarjeta-banco">
                <img src="{% static 'img/cuentas-ia.png' %}" class="card-img-top" alt="Tarjeta y celular">
                <div class="card-body">
                    <h5 class="card-title">Cuentas</h5>
                    <p class="card-text">Consulta tus cuentas y saldos.</p>
                    <a href="{% url 'cuentas_inicio' %}" class="btn btn-primary">Ir a cuentas</a>
                </div>
            </div>
        </div>

        <div class="col-md-4">
            <div class="card h-100 tarjeta-banco">
                <img src="{% static 'img/titulares-ia.png' %}" class="card-img-top" alt="Asesora atendiendo a un cliente">
                <div class="card-body">
                    <h5 class="card-title">Titulares</h5>
                    <p class="card-text">Administra los titulares de las cuentas.</p>
                    <a href="{% url 'titulares_inicio' %}" class="btn btn-primary">Ir a titulares</a>
                </div>
            </div>
        </div>

        <div class="col-md-4">
            <div class="card h-100 tarjeta-banco">
                <img src="{% static 'img/geografica-ia.png' %}" class="card-img-top" alt="Mapa de Argentina">
                <div class="card-body">
                    <h5 class="card-title">Geografía</h5>
                    <p class="card-text">Provincias, departamentos y localidades.</p>
                    <a href="{% url 'geografica_inicio' %}" class="btn btn-primary">Ir a geografía</a>
                </div>
            </div>
        </div>

    </div>

{% endblock %}
```

**Qué hay que notar:**

- `row` + `col-md-4` = tres columnas en pantallas medianas y grandes. En celular se apilan solas.
- `h-100` hace que las tres cards tengan la misma altura.
- `g-4` es la separación entre columnas.

---

## Paso 6: probar

```powershell
python manage.py runserver
```

Revisar:

- [ ] El header tiene logo, título, botón **Gestionar** y los cuatro iconos.
- [ ] El carrusel cambia solo y las flechas/indicadores funcionan.
- [ ] Al hacer clic en una imagen del carrusel se abre la app correspondiente.
- [ ] La barra de navegación tiene cuatro botones.
- [ ] Las cards tienen imagen nítida (no borrosa).
- [ ] En pantalla chica (F12 → icono de celular) todo se apila y no hay scroll horizontal.

Si una imagen no aparece: revisar el nombre del archivo (mayúsculas, tildes, extensión) y que esté dentro de `static/img/`.

---

## Resumen

| Herramienta | Cómo se instala | Cómo se usa |
|---|---|---|
| Bootstrap 5.3.3 | CDN en `base.html` | Clases: `container`, `row`, `col-md-4`, `card`, `btn`, `carousel` |
| Bootstrap Icons | CDN en `base.html` | `<i class="bi bi-nombre"></i>` |
| Carpeta `static/` | Crear `static/css`, `static/js`, `static/img` | `{% load static %}` + `{% static 'ruta' %}` |
| Canva | Sitio web, sin instalación | Diseñar, insertar imagen, exportar PNG 1920 × 1080 |
| Herramienta de IA | Sitio web, sin instalación | Prompt descriptivo, formato 16:9 |

---

## Qué sigue

En la próxima clase vamos a aprender a manipular las entidades del proyecto: haciendo el **CRUD** (crear, leer, actualizar y borrar) con formularios sobre los models, validar los datos que ingresa el usuario y mostrarlos en las plantillas que armamos en esta guía.

Lo que queda para el cierre del proyecto es el **testeo** y la **puesta a punto**.
