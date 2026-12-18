# Documentación del proyecto — CornerUp! · DinaTech

**Programación 2 · UTN FRLP · Tecnicatura Universitaria en Programación · TUP13, Grupo 02 · Proyecto 17**

**Fecha de cierre:** 18/12/2026  
**Versión de código verificada:** [`2ae4af9`](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/commit/2ae4af9d778c68f54158aa0d22101f94114f6935) · `main`


## Organización del equipo y alcance del documento

CornerUp! es un sistema de comandas para restaurantes desarrollado por el grupo 02 de TUP13, para el proyecto 17 de Programación 2. Su recorrido principal conecta el Salón con la Carta, Pedidos y Cocina.

| Integrante | Responsabilidad principal |
| --- | --- |
| Santiago Gomez | Configuración general del proyecto, repositorio, panel de Inicio, navegación y plantillas compartidas, estilos comunes, integración de la Carta y personalizaciones, y coordinación de la entrega. |
| Camila Harguindeguy | App `mesas`: modelo, CRUD, administración, servicios, plano del salón y ocupación. |
| Nicolás Oliva | App `platos`: catálogo, CRUD, filtros y disponibilidad. |
| Hilda Filardo | App `pedidos`: registro y seguimiento de comandas e integración con Mesas y Platos. |

La documentación se organiza por aportes. Cada integrante explica las decisiones, el código y las pruebas de su módulo; los acuerdos entre apps se registran indicando quién propuso o revisó el cambio y quién lo implementó. La instalación y las convenciones comunes están en la parte de Santiago y en el README. Las diferencias de entorno de cada integrante se registran en su propia sección. Los resultados de pruebas se vinculan a la etapa en que fueron ejecutadas, por lo que no se suman los totales históricos de las distintas suites.

La documentación reúne los aportes de los cuatro integrantes. Las colaboraciones se consignan con su autoría real, aunque los commits hayan sido realizados en la rama de otro integrante. La auditoría de entrega se registra al final como una comprobación transversal coordinada por Santiago.


### Flujo funcional compartido

**Salón → Carta → Pedidos y Cocina → Cuenta.** El mozo ubica a los clientes, selecciona una mesa ocupada, elige platos y personalizaciones, confirma el pedido y consulta su preparación. Cocina cambia los estados y el mozo puede revisar la cuenta de la visita actual. El sistema conserva el historial y evita mezclar comandas entre grupos distintos.

El proyecto utiliza Django 5.2.19, SQLite, HTML, Bootstrap y CSS propios. No requiere JavaScript propio, API, pagos reales o permisos por rol para el alcance de la cátedra. Las mejoras futuras se distinguen expresamente de lo implementado.

- [Repositorio del grupo](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02)
- [Carpeta de entrega de la cátedra](https://github.com/TUP-UTN-FRLP/05-programacion-2/tree/main/PROYECTOS/CORNERUP_TUP13_G02)

## Contenido

- [Parte de Santiago Gomez](#parte---santiago-gomez): configuración, diseño común, integración de la Carta y correcciones finales.
- [Parte de Camila Harguindeguy](#parte---camila-harguindeguy): Mesas y Salón.
- [Parte de Nicolás Oliva](#parte---nicolás-oliva): Platos y disponibilidad.
- [Parte de Hilda Filardo](#parte---hilda-filardo): Pedidos, Cocina y cuenta.
- [Auditoría transversal y validación](#auditoría-transversal-y-validación-de-entrega--18-de-diciembre-de-2026): 204 pruebas finales y guía de demostración.

## PARTE - Santiago Gomez

Esta parte reúne mi trabajo en CornerUp!, el proyecto 17 de Programación 2, «Pedidos de un restaurante». Registro los procedimientos que realicé, sus explicaciones y los resultados que comprobé.

### 1. Comprobación de las herramientas

Verifiqué las herramientas desde PowerShell con estos comandos.

```powershell
python --version
python -m pip --version
git --version
```

| Herramienta | Resultado de la comprobación inicial |
| --- | --- |
| Python | 3.14.7 |
| pip | 26.2.1, asociado a Python 3.14 |
| Git | 2.55.0.windows.5 |

Python ejecuta el código del proyecto. pip instala los paquetes que necesita Python. Git registra los cambios y permite compartirlos mediante GitHub.

### 2. Carpeta de trabajo, repositorio y rama personal

Mi copia local del proyecto está en esta carpeta.

```text
C:\Users\Santiago\Project_django\pedidos-restaurante-tup13-g02
```

El repositorio del grupo es público y se encuentra en GitHub.

[Repositorio del proyecto](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02)

Mi rama habitual de trabajo se llama `santiago-gomez`; para las correcciones de entrega también utilicé `entrega-cornerup` (PR #23). Utilicé esta rama para preparar la documentación inicial del repositorio y la guía de trabajo con ramas.

Para comprobar el estado ejecuté este comando.

```powershell
git status -sb
```

La salida que obtuve fue la siguiente.

```text
## santiago-gomez...origin/santiago-gomez
```

La primera parte identifica mi rama local. `origin/santiago-gomez` es su referencia de seguimiento remoto. En esa comprobación Git no mostró archivos pendientes ni diferencias de commits respecto de la referencia disponible localmente.

### 3. Entorno virtual y dependencias

Preparé el entorno virtual `.venv` dentro del proyecto. En la terminal apareció el prefijo `(.venv)`, que indica que el entorno estaba activado.

Utilicé el ejecutable `.venv\Scripts\python.exe` para seleccionar expresamente el Python del proyecto al instalar paquetes y ejecutar Django.

Creé el archivo `requerimientos.txt` en la carpeta principal e indiqué esta dependencia.

```text
Django==5.2.19
```

El operador `==` fija la versión exacta de Django que se solicita instalar. La versión de Python se documenta en el README.

#### Error al consultar Django

Al ejecutar la consulta inicial de versión recibí este mensaje.

```text
No module named django
```

El ejecutable del entorno virtual funcionaba, pero Django todavía estaba pendiente de instalación en ese entorno.

#### Instalación y comprobación

Instalé las dependencias con este comando.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requerimientos.txt
```

`-m pip` ejecuta el gestor de paquetes del Python elegido. `-r requerimientos.txt` indica qué archivo debe leer.

La instalación terminó con este resultado.

```text
Successfully installed Django-5.2.19 asgiref-3.13.0 sqlparse-0.6.1 tzdata-2026.6
```

Django instaló también los paquetes que necesita. La línea `Django==5.2.19` fija Django. Las versiones de las dependencias adicionales que aparecen arriba corresponden a la instalación que realicé.

Después comprobé la versión.

```powershell
.\.venv\Scripts\python.exe -m django --version
```

Resultado obtenido.

```text
5.2.19
```

### 4. Documentación inicial del repositorio

Preparé el README con la presentación del proyecto y las instrucciones para que mis compañeros pudieran comenzar con las mismas versiones de Python y Django.

También incorporé una sección de trabajo con Git que explica cómo crear una rama personal desde la rama compartida, subir los cambios y proponer su integración mediante un pull request.

En los comandos de instalación utilicé el nombre `requerimientos.txt`, que coincide con el archivo que creé.

### 5. Comprobación inicial del proyecto Django

Ejecuté la revisión del proyecto con este comando.

```powershell
.\.venv\Scripts\python.exe manage.py check
```

El resultado fue el siguiente.

```text
System check identified no issues (0 silenced).
```

Esta comprobación confirmó que Django pudo cargar el proyecto y revisar su configuración sin detectar problemas.

`manage.py` permite ejecutar comandos asociados al proyecto. La carpeta `config/` reúne su configuración general.

| Archivo de configuración | Función |
| --- | --- |
| `config/settings.py` | Configura las apps instaladas, la base de datos y las plantillas, entre otras opciones. |
| `config/urls.py` | Define las rutas principales del sitio. |
| `config/__init__.py` | Identifica la carpeta como un paquete de Python. |
| `config/asgi.py` y `config/wsgi.py` | Proporcionan puntos de entrada para servidores compatibles. |

La salida registrada de `check` documenta la comprobación que realicé. Las modificaciones concretas de configuración se incorporarán a este registro cuando las complete.

### 6. Revisión de archivos excluidos de Git

Revisé y compartí el contenido del `.gitignore` del repositorio. El archivo ya incluía estas reglas.

| Regla | Archivo o carpeta que excluye |
| --- | --- |
| `.venv` | El entorno virtual local. |
| `__pycache__/` | La caché de Python. |
| `*.py[codz]` | Archivos compilados de Python. |
| `db.sqlite3` | La base de datos local. |
| `.env` | Archivos de configuración del entorno. |

Durante la revisión identificamos que la línea `# .vscode/` estaba comentada. El signo `#` hace que Git la interprete como un comentario.

### 7. Migraciones y primera ejecución

Apliqué las migraciones iniciales del proyecto con este comando.

```powershell
.\.venv\Scripts\python.exe manage.py migrate
```

El comando aplica a la base local las migraciones que necesitan las apps incorporadas de Django. Con la configuración inicial, la base utiliza SQLite y se guarda en `db.sqlite3`.

Después inicié el servidor de desarrollo.

```powershell
.\.venv\Scripts\python.exe manage.py runserver
```

Comprobé la página de bienvenida desde `http://127.0.0.1:8000/`. Confirmé que las migraciones y la ejecución funcionaron correctamente. `127.0.0.1` identifica mi computadora y `8000` es el puerto del servidor. Para detenerlo se utiliza `Ctrl + C`.

### 8. Revisión de cambios antes del commit inicial

Modifiqué el `.gitignore` y revisé el estado del repositorio.

```powershell
git status -sb
git diff
```

La salida de estado que obtuve fue esta.

```text
## santiago-gomez...origin/santiago-gomez
 M .gitignore
?? config/
?? manage.py
```

`M` identifica un archivo registrado que modifiqué. `??` indica archivos nuevos que todavía estaban sin seguimiento en ese momento.

`git diff` mostró una modificación en la sección de Visual Studio Code del `.gitignore`. El fragmento compartido terminó en las líneas de contexto, antes de mostrar la línea añadida y la eliminada. La modificación exacta se comprueba al revisar el diff completo.

Esta salida registra el estado anterior a preparar los archivos. Después revisé los archivos preparados con `git diff --staged --stat` y creé el commit `aec43e7` (`chore: Inicializando el proyecto Django`). Incluí `.gitignore`, `manage.py` y la configuración inicial en `config/`. Subí el commit con `git push -u origin santiago-gomez`.

### 9. Creación y registro de las apps

Creé las estructuras iniciales de las tres apps.

```powershell
.\.venv\Scripts\python.exe manage.py startapp mesas
.\.venv\Scripts\python.exe manage.py startapp platos
.\.venv\Scripts\python.exe manage.py startapp pedidos
```

Registré `mesas.apps.MesasConfig`, `platos.apps.PlatosConfig` y `pedidos.apps.PedidosConfig` en `INSTALLED_APPS`, dentro de `config/settings.py`. Cada entrada apunta a la clase de configuración de la app. Mi aporte en esta etapa fue preparar las estructuras para que cada responsable pueda desarrollar su módulo.

Ejecuté `manage.py check` y Django informó que no encontró problemas. `manage.py test` encontró y ejecutó cero pruebas en ese momento. Revisé los 22 archivos preparados y subí el commit `75d7d6b` (`chore: preparando las aplicaciones del restaurante`) a `origin/santiago-gomez`.

### 10. Idioma, zona horaria y plantillas

En `config/settings.py` establecí `LANGUAGE_CODE = 'es-ar'` y `TIME_ZONE = 'America/Argentina/Buenos_Aires'`. Así definí el idioma español de Argentina y la zona horaria predeterminada del proyecto.

Creé `templates/` junto a `manage.py` y configuré `'DIRS': [BASE_DIR / 'templates']` dentro de `TEMPLATES` para que Django encuentre las plantillas compartidas. Con `APP_DIRS` habilitado, también puede buscar plantillas dentro de las apps instaladas.

### 11. Inicio de CHINS y Bootstrap

En esta primera etapa, el software se presentaba como **CHINS**. El mozo registra el pedido de una mesa para que cocina pueda consultarlo. En este avance preparé la portada y la navegación compartida.

- En `config/views.py`, agregué `inicio(request)`, que devuelve `render(request, 'inicio.html')`.
- En `config/urls.py`, conecté la ruta raíz `/` con la vista mediante `path('', views.inicio, name='inicio')`.
- En `templates/base.html`, definí los bloques `titulo` y `contenido`. `templates/inicio.html` extiende esa base y muestra **Sistema de gastronomía**.
- Cargué el CSS de Bootstrap 5.3.9 desde un CDN en `base.html`. Las páginas que extiendan la base pueden usar esos estilos. El navegador necesita conexión a internet para descargarlos.
- Separé el encabezado en `templates/includes/navegacion.html` y lo incorporé con `{% include 'includes/navegacion.html' %}`. Usé Bootstrap para la barra del menú, los márgenes del contenido y el aviso celeste de la portada.

Comprobé en el navegador que se vieran la barra de CHINS, el botón **Inicio** y el aviso. Al pulsar **Inicio** desde la portada, el enlace vuelve a `/`, por lo que se mantiene la misma pantalla.

### 12. Conexión de las apps y sus enlaces

Creé `mesas/urls.py`, `platos/urls.py` y `pedidos/urls.py` con su `app_name` y `urlpatterns = []`. En `config/urls.py` usé `include()` para delegar `/mesas/`, `/platos/` y `/pedidos/` a los archivos correspondientes. Cada responsable puede definir las rutas internas de su módulo dentro de su app.

El menú usa `{% url ... as variable %}` para buscar `mesas:lista`, `platos:lista` y `pedidos:lista`. Cada botón aparecerá cuando exista la ruta de listado correspondiente y pueda resolverse sin argumentos. Mientras las listas de rutas estén vacías, el menú muestra solo Inicio.

### 13. Verificación y estado de esta etapa

La revisión posterior del código local confirmó que `manage.py check` termina sin problemas y que `/` responde con HTTP 200. También se verificó que el HTML incluye el nombre CHINS, la referencia a Bootstrap 5.3.9 y el enlace de Inicio a `/`.

En ese momento, los cambios de configuración regional, plantillas, inicio, menú y rutas todavía estaban en la copia local. Después los registré en el commit `4d8155c` y los subí a mi rama `santiago-gomez`.

### 14. Nombre del proyecto y entrega a la cátedra

El equipo eligió **CornerUp!** como nombre definitivo. Actualicé el título de las páginas, el nombre visible en el menú y la portada. El sistema está pensado para registrar el pedido desde la mesa y seguir su preparación hasta la entrega.

La copia de entrega se presentó en `PROYECTOS/CORNERUP_TUP13_G02`. El PR que incorporó esa copia a la rama `main` de la cátedra ya está integrado. El equipo continúa el desarrollo en su propio repositorio. [PR #112 de la cátedra](https://github.com/TUP-UTN-FRLP/05-programacion-2/pull/112)

### 15. Panel de inicio, estilos y avisos

| Archivo | Qué incorporé |
| --- | --- |
| `templates/base.html` | La estructura común del panel, la carga del CSS y la presentación de los mensajes de Django antes del bloque `contenido`. |
| `templates/includes/navegacion.html` | El menú lateral, la marca CornerUp!, el indicador de sección activa y la firma **DinaTech** al pie. |
| `templates/inicio.html` | La portada «Del salón a la cocina» y las tarjetas de acceso a Mesas, Platos y Pedidos. |
| `config/settings.py` | `STATICFILES_DIRS = [BASE_DIR / 'static']` para que Django encuentre los archivos estáticos del proyecto. |
| `static/cornerup/css/panel.css` y `static/cornerup/img/logo-cu.png` | Los estilos del panel y el logo. El marco claro resalta el monograma CU en el lateral y en la portada. |

Definí la paleta del panel mediante variables CSS: petróleo `#172C3B`, azul `#174A70` y gris hielo `#F4F7FB`. La navegación queda al costado en escritorio y pasa arriba en pantallas chicas. Bootstrap organiza las tarjetas en columnas cuando hay espacio.

En `base.html` recorrí `messages` para que todas las pantallas que hereden la plantilla puedan mostrar avisos. El nivel `error` de Django usa `alert-danger` para que Bootstrap lo pinte de rojo. Las vistas de cada app pueden generar los avisos mediante `messages.success()` y `messages.error()`.

Al revisar el panel en el navegador, la página de inicio y el CSS respondieron con HTTP 200. Para el logo apareció HTTP 304, que indica que el navegador pudo reutilizar su copia en caché.

### 16. Integración del panel y corrección de la firma

Subí el panel en el commit `83fd725` y lo integré a `main` mediante un pull request desde `santiago-gomez`. [PR #5 del repositorio del grupo](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/5)

Para integrar sus pantallas, cada responsable puede extender `base.html`, usar el bloque `contenido` y definir la ruta de listado con `name='lista'` dentro de su app. Así se habilita su enlace en el menú compartido.

Después del merge corregí la firma del pie lateral a **DinaTech** en `templates/includes/navegacion.html`. Después la incluí en el mismo commit que las mejoras de las tarjetas de Inicio.

### 17. Mejora de las tarjetas de Inicio

Ajusté el título «Del salón a la cocina» y armé una plantilla reutilizable para las tarjetas de **Mesas**, **Platos** y **Pedidos**. Cada tarjeta usa el mismo HTML y recibe su propio título, descripción, ícono y enlace.

| Archivo | Cambio |
| --- | --- |
| `templates/inicio.html` | Invoca la plantilla de cada tarjeta y le pasa sus datos y la ruta de listado. |
| `templates/includes/acceso_inicio.html` | Define la estructura común. Cuando Django encuentra la ruta de la app, se puede hacer clic en toda la tarjeta. Si la ruta todavía no está disponible, muestra «Pendiente de integración». |
| `static/cornerup/css/panel.css` | Estiliza los íconos y el tamaño adaptable del título con `clamp()`. También resalta las tarjetas al navegar con el teclado o pasar el mouse por un acceso habilitado. |
| `templates/includes/navegacion.html` | Corrige el nombre de la firma del lateral a **DinaTech**. |

Verifiqué que `manage.py check` termina sin errores. Inicio, el CSS y el logo respondieron con HTTP 200. También comprobé que el HTML incluye las tres tarjetas y la firma corregida.

Guardé estos cuatro archivos en el commit `7675907`, lo subí desde `santiago-gomez` y quedó integrado en `main` con el [PR #7](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/7).

### 18. Registro personal del desarrollo

Mantengo este documento organizado en mi parte, con los comandos, resultados y explicaciones de mi trabajo. En las actualizaciones registré los avances confirmados, los problemas y sus soluciones.

Registro los commits y pull requests correspondientes a cada etapa de mi trabajo.

Como referencia para la configuración inicial utilizo `01DJANGOsettings.md`, junto con la consigna y la guía de commits de la cátedra.

### 19. Integración y comprobación de las aplicaciones

Como responsable de la configuración general, las plantillas compartidas y la integración del proyecto, fui actualizando mi copia local a medida que se integraron los pull requests de mis compañeros. Mi tarea en esta etapa fue verificar que los módulos de Mesas, Platos y Pedidos funcionaran juntos, sin atribuirme el desarrollo de las aplicaciones de los demás integrantes.

Para actualizar la rama principal y comprobar los cambios utilicé estos comandos desde PowerShell, con el entorno virtual del proyecto:

```powershell
git switch main
git pull --ff-only origin main
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py test
```

- `git switch main` cambia a la rama principal.
- `git pull --ff-only origin main` trae los commits de GitHub cuando es posible avanzar la rama sin generar un commit de merge.
- `migrate` aplica las migraciones pendientes a la base de datos.
- `test` ejecuta las pruebas automatizadas en una base de pruebas independiente.

Registré estas comprobaciones de integración:

| Commit de main | Resultado |
| --- | --- |
| `c327228` | Actualicé Mesas y Platos, apliqué las migraciones del plano del salón y ejecuté 75 tests correctamente. |
| `08cff58` | Actualicé mi copia con el registro de ocupación de Mesas y la primera versión de Pedidos. Apliqué sus migraciones y ejecuté 108 tests correctamente. |

Mi objetivo de integración fue permitir que el mozo pueda partir de una mesa, tomar su pedido y seguirlo hasta Cocina, manteniendo la identidad de la mesa durante el recorrido. Propuse dejar los roles de empleados y las pantallas diferenciadas como posibles mejoras futuras; el ajuste de accesos duplicados se desarrolla en la sección 21.

### 20. Integración de la carta real y personalización de pedidos

En el [PR #14](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/14) incorporé la ampliación de la Carta a partir del menú del restaurante Viejo Candil, sus precios y las opciones que el mozo puede elegir durante la toma del pedido. Este trabajo cruza las apps Platos y Pedidos, pero se apoya en el CRUD de Nicolás y en el flujo de pedidos de Hilda.

| Área | Aporte |
| --- | --- |
| `platos/models.py` | Agregué el acompañamiento incluido, un código estable de la carta y el modelo `OpcionPlato` relacionado con `Plato`. |
| `OpcionPlato` | Admite variantes, guarniciones, salsas, ingredientes que se quitan, extras y cambios de verdura. Guarda recargo, disponibilidad y variante habitual. |
| Validación de precios | Los platos sin precio y las opciones con recargo pendiente no pueden activarse. Las opciones incluidas tienen recargo cero; los importes y restricciones se validan en el modelo. |
| `platos/carta_demo.py`, `platos/precios_demo.py` y `platos/management/commands/cargar_demo.py` | Datos y comando para cargar la carta sin duplicar platos ni sobrescribir indiscriminadamente las ediciones manuales. |
| `pedidos/borrador.py`, `pedidos/forms.py` y `pedidos/servicios.py` | Borrador asociado a una ocupación, formularios de personalización, cálculo del precio aplicado, resumen y confirmación. |
| `pedidos/models.py` | Precio unitario aplicado, indicaciones, extras, alergia informada e identificador de envío para preservar los datos del pedido y evitar dobles confirmaciones. |

El mozo puede seleccionar distintas preparaciones de un mismo plato, solicitar extras o quitar ingredientes. Si el cliente informa una alergia, el formulario requiere registrar la indicación correspondiente. Cocina muestra el aviso en rojo para que el personal lo vea; se trata de un aviso operativo, no de una garantía alimentaria.

Para que el borrador sea consistente, la confirmación comprueba que la ocupación continúe siendo la misma, que los platos y opciones sigan disponibles y que los precios coincidan con la revisión. Una línea conserva los datos aplicados al confirmar, de modo que modificar posteriormente la Carta no altere su importe histórico.

Este PR incorporó migraciones nuevas de Platos y Pedidos y pruebas de las distintas personalizaciones, los cambios de precio, la ocupación y la doble confirmación. La verificación del PR informó 133 pruebas aprobadas. El [PR #15](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/15) completó la carga con bebidas y sus presentaciones (por ejemplo, copa y botella), incluida la migración `platos/0004_agregar_categoria_bebidas.py`.

### 21. Simplificación del panel de Inicio

Eliminé los botones «Ver pedidos» e «Ir a mesas» contenidos en el recuadro azul porque la navegación y los accesos rápidos ya permitían llegar a esos módulos. Conservé el contenido de presentación y las tarjetas de cada aplicación para evitar accesos repetidos.

Hilda colaboró en la verificación de ese cambio: añadió `config/tests.py` con `PanelDeInicioTest`, que comprueba la ausencia de los botones duplicados y la conservación de los accesos rápidos. Su commit `7adae69` se integró con mi rama en el [PR #20](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/20), con 186 pruebas aprobadas, sin migraciones nuevas. La decisión y el cambio visual corresponden a mi trabajo; la prueba es aporte de Hilda.

### 22. Corrección final por visita y preparación de la entrega

La primera auditoría integral de la versión `9dd0ac3` encontró que dos ocupaciones históricas de una misma mesa podían agruparse en Cocina y que el admin de Pedidos permitía altas o cambios de estado que el flujo habitual rechazaba. También faltaban detalles en el README.

En el [PR #23](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/23), desde la rama `entrega-cornerup`, corregí estos puntos sin reemplazar el trabajo de base de Camila, Nicolás y Hilda:

- **Identidad de visita:** añadí `Pedido.ocupada_desde`, que conserva la hora de la ocupación en el momento de crear o confirmar un pedido. La migración `0003_pedido_ocupada_desde.py` recupera la visita actual de los registros que pueden identificarse; los pedidos históricos sin ese dato se mantienen sin asignarles una visita inventada.
- **Cocina y cuenta:** `clave_visita` identifica los pedidos por mesa y ocupación; los históricos sin hora conservan tarjetas individuales. La vista y `comandas_por_mesa()` usan esa clave, y el servicio `avanzar_grupo()` rechaza selecciones mezcladas de diferentes visitas. La cuenta consulta exclusivamente la ocupación actual.
- **Admin de Pedidos:** incorporé `PedidoAdminForm` para validar que la mesa esté ocupada y abierta, que el plato esté activo y que el alta empiece en Pendiente. En edición, mesa y plato quedan de solo lectura y solo se acepta conservar el estado o avanzar al siguiente. El precio y la visita se registran al crear.
- **Pruebas:** incorporé cinco nuevos tests de regresión (dos de visitas y tres del administrador), además de adaptar los datos de algunas pruebas de Mesas para respetar el nuevo contrato.
- **README:** actualicé la identidad del sistema, integrantes, responsabilidades, entidades, reglas, instalación, pruebas, datos de ejemplo y futuras mejoras.

El commit `3a0fcb2` fue integrado el 18/12 mediante el PR #23 en el commit de `main` `2ae4af9`. La auditoría transversal del final registra la nueva comprobación de esta versión.

## PARTE - Camila Harguindeguy

**Responsabilidad:** Mesas y plano del Salón.  
**Rama de desarrollo:** `camila-harguindeguy`.

Mi trabajo se centra en la app `mesas`, desde el modelo y el CRUD inicial hasta la organización visual del salón y el flujo de ocupación. Utilizo las estructuras de Django, la configuración, la plantilla base y la navegación preparadas por Santiago. Coordino con Hilda los datos que Pedidos necesita para identificar las mesas y sus ocupaciones.

### 1. Preparación del entorno personal

Seguí las instrucciones de instalación del README desde Windows con VS Code. Cloné el repositorio del equipo:

```powershell
git clone https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02.git
```

En un primer momento lo cloné dentro de OneDrive. Al ejecutar `python -m venv .venv`, tanto Git Bash como PowerShell devolvieron `[WinError 2] El sistema no puede encontrar el archivo especificado`. No confirmé la causa exacta. Volví a clonar el repositorio fuera de OneDrive, en `C:\Users\54221\Proyectos`, y allí pude crear el entorno sin problemas.

También tuve un error `too many arguments` al usar `cd` desde Git Bash porque la ruta contenía espacios. Lo resolví poniendo la ruta entre comillas y configuré PowerShell como terminal predeterminada de VS Code.

Instalé las dependencias mediante `.\.venv\Scripts\python.exe -m pip install -r requerimientos.txt`. Comprobé que `manage.py check` no detectara problemas, que `migrate` se aplicara correctamente y que la portada funcionara en `http://127.0.0.1:8000/`.

Creé mi rama desde la versión actualizada de `main`:

```powershell
git switch main
git pull --ff-only
git switch -c camila-harguindeguy
```

Mi instalación de Python era 3.14.5, mientras que Santiago documentó 3.14.7. Más adelante comprobé que el comando `py` había seleccionado Python 3.12 para crear el entorno. A pedido de Santiago, volví a crear `.venv` con `python -m venv .venv` y confirmé Python 3.14.5, Django 5.2.19 y las pruebas de Mesas aprobadas. Las dos instalaciones utilizan la misma versión menor de Python (3.14) y la misma versión de Django.

### 2. Modelo Mesa y acuerdo de integración con Pedidos

Definí el modelo `Mesa` en `mesas/models.py` con los siguientes campos iniciales:

| Campo | Tipo y finalidad |
| --- | --- |
| `numero` | Entero positivo y único; mensaje «Ya existe una mesa con ese número.» |
| `capacidad` | Entero positivo; rango de 1 a 20 personas. |
| `abierta` | Booleano con `default=True`; indica si la mesa está habilitada para recibir pedidos. |

Al principio implementé las validaciones en `clean()` con `ValidationError`. Elegí el límite máximo de 20 personas. El método `__str__()` devuelve «Mesa N», una representación legible en el admin y en los formularios. En `Meta` definí los nombres singular y plural y el ordenamiento por número.

Con Hilda acordé que el módulo de Pedidos consulte `abierta`: una mesa cerrada no debe admitir pedidos. Pedido utiliza una relación `ForeignKey('mesas.Mesa', on_delete=models.PROTECT, related_name='pedidos')`. Con `PROTECT` se evita eliminar una mesa que tiene pedidos asociados; la regla de alta y transición de pedidos corresponde a la app de Hilda.

La primera migración de Mesas creó el modelo. En un primer intento `makemigrations` informó «No changes detected»; no identifiqué el motivo, pero al volver a ejecutar el comando se creó la migración y pude aplicarla con `migrate`.

### 3. Administración y CRUD inicial

Registré `Mesa` en `mesas/admin.py` mediante `MesaAdmin`. Configuré `list_display`, el filtro por `abierta` y la búsqueda por número. Creé un superusuario local para probar el panel; guardé la Mesa 4 con capacidad 4 y comprobé que una capacidad de 0 mostrara un error.

| Archivo o carpeta | Implementación |
| --- | --- |
| `mesas/forms.py` | `MesaForm`, un `ModelForm` con los tres campos iniciales del modelo. |
| `mesas/servicios.py` | `eliminar_mesa(mesa)`: convierte `ProtectedError` en `ValidationError` y recomienda cerrar la mesa cuando tiene pedidos. |
| `mesas/views.py` | Vistas funcionales `lista`, `detalle`, `crear`, `editar` y `eliminar`, con avisos de Django. |
| `mesas/urls.py` | `app_name = 'mesas'` y ruta `lista` sin argumentos, compatible con el menú preparado por Santiago. |
| `mesas/templates/mesas/` | `lista.html`, `detalle.html`, `formulario.html` (alta y edición) y `confirmar_baja.html`. Extienden `base.html` y usan sus bloques `titulo` y `contenido`. |

La baja protegida fue una decisión coordinada con Hilda. Si una mesa tiene pedidos, se muestra «No se puede dar de baja la Mesa N porque tiene pedidos. Si ya no se usa, marcala como cerrada.».

Probé desde el navegador el alta de la Mesa 8 con capacidad 6, el rechazo de capacidad 0, la edición para cerrarla y la eliminación, comprobando los mensajes correspondientes.

En un intento usé el botón de ejecución de Code Runner sobre `models.py` y apareció `ModuleNotFoundError: No module named 'django'`. El botón ejecutaba el archivo suelto, en lugar de iniciar un comando de Django con el entorno del proyecto. Desde entonces utilicé los comandos de `manage.py` en la terminal.

### 4. Pruebas y primeros commits

En la primera implementación preparé 15 pruebas con `TestCase`: siete del modelo, una del servicio de baja y siete de vistas. `manage.py test mesas` finalizó con 15 pruebas aprobadas. La prueba específica de baja de una mesa con pedidos quedaba condicionada a la disponibilidad del modelo de Pedidos.

Subí mi rama con `git push -u origin camila-harguindeguy`.

| Commit | Aporte |
| --- | --- |
| `7b4978e` | feat: agrego el modelo Mesa con validaciones y admin |
| `866f43f` | feat: agrego el CRUD de mesas con regla de baja y tests |
| `77e69e8` | fix: completo la plantilla de detalle de mesa |
| `8d2eab4` | test: agrego prueba de la pantalla de detalle de mesa |

En el commit `866f43f`, `detalle.html` se había subido vacío porque el archivo aún no estaba guardado en disco. Lo corregí en `77e69e8` y agregué una prueba sobre el contenido de la pantalla de detalle.

Abrí el [PR #8, «feat: CRUD de mesas»](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/8), desde mi rama hacia `main`, inicialmente con cuatro commits y doce archivos de Mesas. Este PR pertenece al repositorio de trabajo del equipo, no al PR #112 de entrega de la cátedra. Se integró en `main` mediante el commit `f034a61` el 15/12, después de las correcciones de validación.

### 5. Corrección de las validaciones tras la revisión del PR #8

Santiago detectó que los datos de tipo incorrecto, como `Mesa(numero="abc", capacidad=4)` o `Mesa(numero=4, capacidad="abc")`, podían hacer que `full_clean()` lanzara un `TypeError` al ejecutar las comparaciones de `clean()` en lugar de devolver un `ValidationError`.

Para corregirlo pasé las reglas a validadores de campo:

- En `numero`, `MinValueValidator(1)`, conservando `unique=True` y el mensaje de repetido.
- En `capacidad`, `MinValueValidator(1)` y `MaxValueValidator(20)`, con el mensaje «La capacidad debe estar entre 1 y 20 personas.».
- Eliminé en esa etapa el método `clean()` porque había quedado vacío. Volví a utilizarlo más adelante para las validaciones que requieren varios campos del plano y la ocupación.

Agregué `test_numero_con_texto_es_invalido` y `test_capacidad_con_texto_es_invalida`. Ambos verifican `ValidationError` y el campo en `message_dict`. Django generó la migración `0002_alter_mesa_capacidad_alter_mesa_numero.py`.

Al incorporar los tests apareció un `IndentationError` en `tests.py`; corregí la indentación reemplazando el archivo completo y volví a ejecutar las pruebas.

`makemigrations --check --dry-run` informó «No changes detected» y `test mesas` finalizó con 17 pruebas aprobadas. Subí la corrección en `5b475a6` al PR #8.

### 6. Incorporación del plano del Salón sin JavaScript

El equipo aprobó agregar un plano editable del salón. Implementé los movimientos mediante formularios de Django y botones de flechas que desplazan los objetos de a 20 píxeles. Así no fue necesario incorporar JavaScript.

Amplié el modelo `Mesa` con:

| Campo o propiedad | Función |
| --- | --- |
| `forma` | Redonda, cuadrada o larga. |
| `pos_x`, `pos_y` | Coordenadas de la mesa en el plano. |
| `personas` | Cantidad de clientes sentados. |
| `sillas_extra` | Cantidad de sillas adicionales, entre 0 y 2. |
| `ocupada`, `lugares` | Propiedades calculadas a partir del estado y la capacidad. |

Implementé validaciones en `clean()` para impedir que una mesa salga del plano o se cierre con clientes, cuidando las comparaciones numéricas. También creé `ElementoPlano` para representar entrada, barra, cocina, baños, ventanal y columna, con posición y tamaño.

La migración `0003_plano_del_salon` añadió los campos, el modelo nuevo y una distribución inicial de las mesas existentes.

#### Servicios del Salón

| Servicio | Regla o acción |
| --- | --- |
| `ubicar_clientes` | No permite sentar clientes en una mesa cerrada u ocupada ni superar sus lugares, contando hasta dos sillas extra. |
| `liberar_mesa` | Finaliza la ocupación de la mesa. |
| `eliminar_mesa` | Además de la protección por pedidos, evita eliminar una mesa con clientes. |
| `mover`, `cambiar_forma` | Modifican la ubicación o geometría sin salir de los límites del plano. |
| `agregar_elemento`, `girar_elemento`, `redimensionar_elemento` | Gestionan los elementos del salón respetando los límites. |

Creé dos pantallas con funciones diferentes: `/mesas/salon/` para operar mesas durante el servicio y `/mesas/salon/armar/` para configurar el plano. En la primera versión, ubicar clientes dirigía a `pedidos:crear?mesa=<pk>` cuando esa ruta existía; de lo contrario regresaba al plano. Esta decisión se modificó posteriormente para separar el asiento de los clientes de la toma del pedido.

Probé el armado, la creación y el movimiento de una entrada, la ubicación de clientes y la liberación de mesas. En esa etapa la suite completa ejecutó 46 pruebas aprobadas (42 eran de Mesas). Subí el commit `7e9d48e`. La integración del acceso «Salón» al menú común se coordinó con Santiago.

### 7. Corrección de la distribución, migraciones y capacidad

En la revisión de Santiago se reprodujeron cuatro problemas:

- Dos mesas nuevas podían quedar en las mismas coordenadas (290, 260).
- Al migrar 26 mesas desde 0002, las últimas seis quedaban encimadas en `y = 500`.
- Se podía reducir a dos lugares la capacidad de una mesa con cuatro personas sentadas.
- Cambiar a forma Larga una mesa cercana al borde podía provocar un error HTTP 500: `'MesaForm' has no field named 'pos_x'`.

Implementé la búsqueda del primer lugar libre al crear una mesa, respetando una separación de 34 píxeles para evitar que las sillas se superpongan. Cuando el plano está lleno, la mesa se guarda sin coordenadas, aparece en «Sin lugar en el plano» y puede utilizar «Buscarle lugar». Al cambiar de forma, se conserva la posición si es válida; de lo contrario se busca un lugar libre.

Como la migración 0003 ya estaba aplicada en bases del equipo, la conservé y agregué `0004_ubicar_mesas_sin_superponer`. La nueva migración mantiene las mesas válidas, corrige las superpuestas y redistribuye cuando hace falta. En la prueba con 26 mesas se conservaron las 26: 25 quedaron ubicadas y una quedó sin lugar, sin superposiciones.

En `Mesa.clean()` incorporé el control que impide guardar la capacidad cuando `capacidad + sillas_extra < personas`. Si las sillas disponibles alcanzan, la edición se permite. El error se muestra junto al campo Capacidad.

Agregué 15 pruebas para la creación consecutiva, plano lleno, cambio de forma, edición válida e inválida de una mesa ocupada y migraciones desde 0002 y 0003. Resultados: 57 pruebas de Mesas y 61 de la suite completa, todas aprobadas. Subí el commit `d3b1cf6`.

### 8. Movimiento sin superposición entre mesas

Santiago reprodujo un caso que todavía permitía superponer dos mesas al moverlas con flechas: desde (14, 14) y (132, 14), seis movimientos permitían que la primera terminara en (134, 14).

Corregí `mover()` en `mesas/servicios.py` para calcular primero una posición candidata y compararla mediante `se_tapan()` con las otras mesas del plano, excluyendo la mesa que se mueve. Si existe colisión, el servicio lanza `ValidationError`, muestra «La Mesa N no puede ir ahí…» y conserva la última ubicación válida. Utilicé la misma separación de 34 píxeles que la distribución automática.

Agregué cuatro pruebas: rechazo del choque y conservación de coordenadas, rechazo desde la vista con su aviso, movimiento hacia un lugar libre y rechazo de la colisión en el sentido inverso. Resultado: 61 pruebas de Mesas y 65 de la suite completa, todas aprobadas. Subí el commit `826581a`.

### 9. Ocupación y recorrido hacia Pedidos

Santiago propuso que el mozo pueda sentar a los clientes y registrar el pedido más tarde, sin verse obligado a pasar a la Carta en ese momento. Implementé el cambio en Mesas y lo probé con el módulo de Hilda.

- El botón «Ubicar clientes» guarda la ocupación y su hora, vuelve al plano y mantiene seleccionada la mesa.
- El listado, el detalle y el plano comparten la clasificación Libre, Ocupada y Cerrada. Incorporé `mesa.estado`, que reutiliza `estado_de()`, y la plantilla compartida `_estado.html`.
- El detalle de una mesa ocupada muestra cuántas personas están sentadas y desde cuándo.
- Tanto el plano como el detalle ofrecen «Tomar pedido» cuando la mesa está abierta, ocupada y existe la ruta `pedidos:crear`. El enlace incluye `?mesa=<pk>`; si Pedidos no dispone de esa ruta, la pantalla de Mesas continúa funcionando.

El registro de la hora de ocupación se incorporó en la migración `0005_mesa_ocupada_desde.py`. En el [PR #12](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/12) también configuré `personas`, `sillas_extra` y `ocupada_desde` como campos de solo lectura en el admin, para que los cambios de ocupación pasen por Salón. Santiago integró ese PR.

Agregué diez pruebas del recorrido, incluyendo la presencia y ausencia de la ruta de Pedidos. Con Pedidos integrado, se ejecutaron 118 tests correctamente. En la prueba conjunta con Hilda, ubiqué tres personas en la Mesa 1, confirmé que quedaba ocupada sin pedidos, accedí desde el detalle a «Tomar pedido», envié el pedido asociado a esa mesa y verifiqué su llegada a Cocina. También comprobamos el rechazo del envío si la mesa se liberaba o cerraba antes de confirmar.

Revisé la interfaz a 390 píxeles de ancho; quedó pendiente probarla en un celular real. Subí el commit `a06be5d` y abrí el [PR #13](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/13), que posteriormente se integró en `main` con el commit `8910d96`.

### 10. Mejora de la edición del plano

Primero trabajé el boceto del armado del salón y después lo trasladé al código. Incorporé la creación y edición de mesas directamente dentro del plano, sin tener que cambiar de pantalla.

Mover las mesas mediante las flechas físicas del teclado requeriría JavaScript. Para respetar el alcance de la cátedra utilicé el comportamiento de los botones y formularios: al pulsar una flecha, Enter permite repetir la acción cuando el botón conserva el foco.

Al probarlo encontré que la pantalla subía y bajaba con cada movimiento. Identifiqué el desplazamiento animado de Bootstrap y el movimiento de los propios controles junto con la mesa como causas. Lo resolví con una barra de flechas fija en la parte superior del plano.

En esta etapa informé 154 pruebas aprobadas. No registré un hash de commit específico para esta última mejora en este documento.

### 11. Salón como acceso principal y resumen de la mesa

La evolución del armado registrada en la sección 10 quedó integrada mediante el [PR #17](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/17). Al añadir una mesa desde el propio plano, se genera el próximo número y se busca un lugar libre; si no entra, se informa y no se crea desde esa pantalla. El listado anterior mantenía la opción de mesas sin lugar, por lo que son comportamientos de distintas operaciones y no una contradicción.

En el [PR #19](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/19) adapté el acceso de Mesas para abrir directamente el Salón. El panel derecho resume el estado, tiempo de ocupación, personas, hora de apertura, productos pedidos, importes y total, con los botones «Tomar pedido» y «Ver cuenta» cuando corresponde. La cuenta y las reglas de Pedidos se conservan en el módulo de Hilda; mi aporte es integrarlas en la interfaz del Salón.

Agregué comprobaciones para mesas sin pedidos, muchos platos y nombres largos, importes faltantes, ocupación de otro día, sillas adicionales, liberación y nueva ocupación. También versioné la referencia del CSS para evitar reutilizar estilos desactualizados.

El PR #19 quedó integrado el 17/12. El [PR #22](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/22) eliminó dos archivos duplicados que habían quedado de más, sin introducir una nueva funcionalidad. Con estos avances cerré la integración del Salón con el resto del sistema.

### 12. Resumen de pruebas por etapa y estado de coordinación

| Etapa | Tests de Mesas | Suite del entorno de esa etapa |
| --- | --- | --- |
| CRUD inicial | 15 | No informado |
| Validadores de campo | 17 | No informado |
| Plano inicial | 42 | 46 |
| Distribución y capacidad | 57 | 61 |
| Movimiento sin choques | 61 | 65 |
| Flujo coordinado con Pedidos | No informado por separado | 118 |
| Mejora del armado del plano | No informado por separado | 154 |

Estos son resultados históricos de mis comprobaciones y de las pruebas conjuntas del momento; no representan cantidades acumulables. La confirmación de la versión integrada se documenta en la auditoría transversal al final.

El acuerdo sobre `abierta`, `__str__()`, la relación de Pedidos con Mesas y la integración de comandos de ocupación quedó registrado en las secciones anteriores. La coordinación de datos de ejemplo y la comprobación visual en un dispositivo real forman parte de las verificaciones comunes de entrega.

## PARTE - Nicolás Oliva

**Responsabilidad:** catálogo de Platos, CRUD, filtros y control de disponibilidad.  
**Rama de desarrollo:** `nicolas-oliva`.

Mi trabajo se concentra en `platos/`. El catálogo registra los productos que el restaurante puede ofrecer, y sus servicios permiten que Pedidos consulte la carta. Las ampliaciones posteriores de personalización y carga de datos corresponden a Santiago, y el interruptor y los servicios para platos pausados se completaron en coordinación con Hilda.

### 1. Modelo Plato y administración (PR #6)

El primer desarrollo del catálogo quedó integrado mediante el [PR #6](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/6). La descripción y el diff de ese PR permiten reconstruir esta etapa inicial, que no estaba detallada en mi registro local posterior.

Definí el modelo `Plato` en `platos/models.py` con los siguientes campos iniciales:

| Campo | Tipo y finalidad |
| --- | --- |
| `nombre` | `CharField` de hasta 120 caracteres, único y obligatorio. |
| `categoria` | Elección entre las 11 categorías originales de la carta. |
| `descripcion` | Texto opcional para ingredientes o preparación. |
| `precio` | `DecimalField` con dos decimales y un mínimo de 0,01 en la versión inicial. |
| `activo` | Booleano, indica si el plato está disponible. |

El modelo utiliza `__str__()` para devolver el nombre, ordena por categoría y nombre y recorta los espacios del nombre en `clean()`. Esta primera migración, `platos/0001_initial.py`, creó el modelo para que Pedidos pudiera referenciarlo mediante una relación protegida.

Registré `PlatoAdmin` con columnas de nombre, categoría, precio y disponibilidad, filtros por categoría y estado, y búsqueda por nombre y descripción. Agregué pruebas del precio válido, cero, negativo y no numérico.

### 2. CRUD, búsqueda y servicios (PR #10)

En el [PR #10](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/10) completé la gestión de platos. Corregí `clean()` para controlar el tipo de nombre antes de aplicar operaciones de texto y devolver un error de validación en vez de una excepción de Python.

| Archivo | Implementación |
| --- | --- |
| `platos/forms.py` | `PlatoForm` para alta y edición. |
| `platos/views.py` | Vistas `lista`, `detalle`, `crear`, `editar`, `eliminar` y `toggle_activo`. |
| `platos/urls.py` | Rutas del catálogo con nombres propios dentro del namespace de la app. |
| `platos/servicios.py` | `menu_disponible()` agrupa por categoría los platos activos y omite las categorías vacías; `eliminar_plato()` controla `ProtectedError` para preservar los pedidos asociados. |
| `platos/templates/platos/` | Pantallas de listado, detalle, formulario y confirmación de baja, con herencia del diseño común. |
| `platos/static/platos/css/platos.css` | Estilos específicos de la aplicación, compatibles con el panel de CornerUp!. |
| `platos/tests.py` | Pruebas de modelo, servicios y vistas. |

El catálogo permite filtrar y buscar platos, obtener la ficha de cada producto y administrar su disponibilidad. La regla de protección por pedidos evita borrar productos que forman parte del historial del restaurante. Con `menu_disponible()`, el módulo de Hilda puede obtener los platos que realmente pueden pedirse.

La ampliación posterior del modelo con opciones de preparación, acompañamientos, precios pendientes y bebidas fue realizada por Santiago en los PR #14 y #15. Se explica en su parte para no duplicar su aporte.

### 3. Sincronización con la evolución general de CornerUp!

Trabajé con PowerShell en `C:\proyectos\pedidos-restaurante-tup13-g02`. Antes de aplicar correcciones ejecuté `git fetch origin` para actualizar las referencias remotas y revisé el historial de `origin/main` y `origin/santiago-gomez`. Observé que Camila ya había integrado el PR #19 y existían cambios de Santiago y la rama de Hilda.

Ejecuté `git merge origin/main` desde `nicolas-oliva`. Git realizó un avance rápido, de `4caea83` a `d245333`, con 54 archivos actualizados. Entre ellos estaban `platos/carta_demo.py`, `platos/precios_demo.py`, `platos/management/commands/cargar_demo.py` y las migraciones nuevas del proyecto. No realicé migraciones nuevas propias durante esta corrección.

### 4. Disponibilidad desde el listado y carta del mozo (PR #21)

La revisión del equipo requería que el estado de disponibilidad de cada plato se pudiera cambiar directamente desde el catálogo y que la carta para el mozo mostrara los platos pausados sin permitir pedirlos.

Trabajé sobre los cinco archivos de `platos/` incluidos en los materiales de corrección. Como `git apply` no encontró la ruta relativa, extraje el ZIP y copié únicamente esos archivos a sus ubicaciones correspondientes. Hilda implementó de manera paralela los mismos cambios en la rama del módulo, más las pruebas, en los commits `74ecd5c` y `706b52e`. Al sincronizar, conservamos esa implementación remota y no duplicamos las funcionalidades.

| Archivo | Cambio conservado en la versión integrada |
| --- | --- |
| `lista_platos.html` | Columna «Disponible», identificador de fila, estilo para platos pausados y formulario POST a `platos:toggle_activo`, con CSRF, destino de regreso y botón accesible `role="switch"` / `aria-checked`. |
| `platos.css` | Apariencia del interruptor, pista y bolita, foco visible y atenuación del contenido de la fila pausada. |
| `views.py` | Retorno seguro al destino `siguiente` mediante `url_has_allowed_host_and_scheme` o a la lista como alternativa. Conserva la comprobación de que no se puede activar un plato sin precio. |
| `servicios.py` | `menu_para_mozo()` incluye activos y pausados; `platos_no_disponibles()` devuelve sus nombres ordenados. Se mantiene el contrato original de `menu_disponible()` para los platos activos. |
| `tests.py` | Clase `DisponibleDesdeLaListaTest`, añadida sin eliminar las pruebas previas. |

El interruptor utiliza un formulario POST, no JavaScript. Las funciones adicionales son consumidas por Pedidos; Hilda implementó en su propio módulo la visualización y el bloqueo de platos pausados. Así se separa la administración de la carta de la toma del pedido.

### 5. Verificación, conflicto de Git y solución

Antes de subir mi versión local comprobé con `git status` que solo estaban modificados los cinco archivos de `platos/`. `check` no encontró problemas, `makemigrations --check --dry-run` no detectó cambios y `test` ejecutó 188 pruebas en 15,636 segundos, con resultado OK.

Registré mi avance en `fc78dfb`. Al intentar hacer push, Git rechazó la actualización porque la rama remota contenía commits más recientes. Al traerlos se detectaron conflictos en los cinco archivos. Como el equipo ya había implementado y verificado la misma corrección en la rama remota, conservé su versión en este merge concreto:

```powershell
git pull origin nicolas-oliva
git checkout --theirs platos/servicios.py platos/static/platos/css/platos.css platos/templates/platos/lista_platos.html platos/tests.py platos/views.py
git add platos/
git commit -m "Integro cambios de origin/nicolas-oliva"
git push origin nicolas-oliva
```

El commit `fd57640` resolvió los conflictos. Este uso de `--theirs` fue una decisión puntual para no mantener dos implementaciones equivalentes; no debe aplicarse automáticamente en otros conflictos.

### 6. Verificación visual y ajustes de la Carta

Levanté el servidor de desarrollo e hice comprobaciones manuales:

- Un error 404 se debió a que la dirección pegada tenía caracteres extra. Al abrir `http://127.0.0.1:8000/` correctamente, la portada cargó.
- La vista de Platos devolvía `OperationalError: no such column: platos_plato.acompanamiento_incluido`: la base local no tenía las migraciones nuevas. Ejecuté `python manage.py migrate` y se resolvió.
- La carta del restaurante Viejo Candil ya estaba incluida en los archivos de datos y el comando creados por Santiago. Para cargarla en la base local seguí la instrucción `python manage.py cargar_demo`.
- El texto del buscador aparecía recortado. Agregué a `.platos-buscador-grupo` en el CSS `min-width: 240px` y `flex-shrink: 0` para que el campo conservara su ancho. Subí el commit `14a524a`.

### 7. Cierre de mi rama y aportes registrados

El [PR #21](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/21) pasó de `nicolas-oliva` a `main` e incluyó cinco archivos de Platos. Aunque mi nota original lo marcaba como pendiente, se confirmó su integración el 17/12 por la noche (hora argentina), en `3b7641a`.

| Commit | Autor y aporte |
| --- | --- |
| `74ecd5c` | Hilda: interruptor de disponibilidad y funciones de la carta del mozo. |
| `706b52e` | Hilda: tests de disponibilidad y menú del mozo. |
| `fc78dfb` | Nicolás: aplicación local de las correcciones. |
| `fd57640` | Nicolás: resolución de los conflictos y conservación de la implementación remota ya verificada. |
| `14a524a` | Nicolás: ajuste visual del buscador. |

Las 188 pruebas corresponden a mi comprobación local previa al merge. La comprobación informada en el PR #21 fue de 199 pruebas aprobadas, sin omitir las dos pruebas de carta con platos pausados. La suite integrada posterior se encuentra en la auditoría final.

## PARTE - Hilda Filardo

**Responsabilidad:** toma de pedidos, seguimiento de Cocina y cuenta de la mesa.  
**Rama de desarrollo:** `hilda-filardo`.

Mi trabajo se centra en `pedidos/`. Esta aplicación utiliza los datos de Mesa y Plato para generar los pedidos, controlar las reglas de negocio y gestionar sus estados. La carta personalizada fue ampliada por Santiago después de mi primera versión; mis mejoras posteriores se integraron respetando esa ampliación.

### 1. Preparación del entorno en macOS

Cloné el repositorio, lo abrí en VS Code y habilité la confianza en la carpeta. Revisé `git status`, `git remote -v` y `git branch -a`, confirmé que el árbol estaba limpio y actualicé `main` antes de crear mi rama.

Trabajo con macOS y zsh, por lo que adapté los comandos de instalación de Santiago. Mi equipo utiliza Python 3.13.15 porque no admite la versión de macOS necesaria para mi instalación de Python 3.14. Django 5.2.19 funciona en este entorno, utilizando las dependencias del mismo `requerimientos.txt`.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requerimientos.txt
.venv/bin/python --version
.venv/bin/python -m django --version
.venv/bin/python manage.py migrate
.venv/bin/python manage.py runserver
```

En zsh la ruta de mi carpeta con el signo de exclamación necesitó comillas simples, `cd ~/Documents/'CornerUp!'`, en lugar de las rutas de Windows. El comando `code` no estaba habilitado; abrí el proyecto desde Archivo → Abrir carpeta.

La verificación inicial de Django no mostró errores. Probé la portada todavía llamada CHINS y confirmé que `.venv` y `db.sqlite3` estaban excluidos del control de versiones. Tras integrar el PR #5 de Santiago, actualicé mi rama con `git merge main` y confirmé que aparecieran la marca CornerUp!, los accesos de las aplicaciones y los mensajes de Django en la base compartida, dos cambios que le había solicitado.

### 2. Contratos de integración y primera versión de Pedidos

Acordé con Camila la relación protegida de Pedido a Mesa y el uso de los datos de la mesa para validar el alta. La decisión de impedir la baja de mesas con pedidos quedó explicada en su parte; mi responsabilidad fue definir la relación:

```python
mesa = models.ForeignKey('mesas.Mesa', on_delete=models.PROTECT, related_name='pedidos')
```

Pedido también referencia a `Plato` mediante una ForeignKey protegida. Esto evita perder datos del historial cuando se intenta eliminar una mesa o un producto con pedidos. Los modelos base de Camila y Nicolás llegaron a mi rama a medida que se integraron sus PR.

En la primera versión de `pedidos/models.py` definí `mesa`, `plato`, `cantidad` con `MinValueValidator(1)`, `estado` con `TextChoices` y `creado` con `auto_now_add`. También implementé `siguiente_estado()` para validar el paso al estado siguiente. El primer diseño contemplaba pendiente, en preparación y servido; antes de integrar la app lo ajusté al flujo definitivo de cuatro estados.

En `servicios.py` creé `crear_pedido()`, que validaba la mesa y ejecutaba `full_clean()` antes de guardar, y `avanzar_estado()`. La versión inicial incluía `PedidoForm`, administración, vistas funcionales, rutas y las plantillas `lista.html`, `detalle.html` y `alta.html` con herencia de la base.

Inicialmente aparecieron `fields.E300` y `fields.E307` porque los modelos relacionados aún no estaban en mi rama. Se resolvieron al sincronizar los módulos. Practiqué la lógica de estados en Python puro antes de incorporarla y revisé el código para corregir imports duplicados, espacios y saltos de línea.

### 3. Integración del pedido con Salón y Cocina (PR #11)

En el [PR #11](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/11) adapté la app a la ampliación del salón de Camila y al servicio `menu_disponible()` de Nicolás. El modelo pasó a tener el orden de estados definitivo:

**Pendiente → En preparación → Listo → Entregado**

Implementé `etiqueta_siguiente_estado()` para generar el texto del botón. Como mi primera migración aún no se había publicado, rehice `0001_initial` sobre mi base local de prueba antes de compartirla con el equipo. Las migraciones compartidas y ya aplicadas no se deben borrar ni reemplazar.

| Servicio o pantalla | Función |
| --- | --- |
| `validar_mesa(mesa)` | Comprueba que la mesa esté abierta y tenga clientes. |
| `crear_pedidos(mesa, cantidades)` | Rechaza cantidades negativas, falta de platos seleccionados y productos no disponibles; registra una línea por plato con `full_clean()` y `transaction.atomic()`. |
| `avanzar_estado(pedido)` | Permite avanzar al estado siguiente sin saltear ni retroceder. |
| Formulario de toma | `forms.Form` con un campo por plato activo, agrupado por categoría. |
| `pedidos:crear?mesa=<pk>` | Recibe la mesa elegida en Salón, permite tomar el pedido y mostrar los avisos. |
| `pedidos:lista` | Vista de Cocina, con pedidos en curso, filtros por estado y un filtro para los entregados. |
| `pedidos:detalle`, `pedidos:avanzar` | Detalle y avance mediante POST. |

Incorporé el filtro de categorías mediante CSS `:target`, una lista compacta en dos columnas, la barra de categorías y el botón «Enviar a cocina» fijos y el enlace al detalle. No se utilizó JavaScript propio.

Escribí 18 pruebas de Pedidos, incluida la protección de una mesa con pedidos al ejecutar su baja. En una comprobación de la suite completa se ejecutaron 93 pruebas correctamente. Probé sentar clientes en la Mesa 4, registrar el pedido y avanzar sus estados desde Cocina.

#### Correcciones solicitadas por Santiago

- Si un plato se pausa mientras el mozo prepara el pedido, se informa cuál ya no está disponible y se rechaza el envío, conservando las cantidades válidas.
- Para evitar que un segundo envío avance de nuevo el mismo pedido, `avanzar_estado(pedido, desde=...)` comprueba el estado de partida y realiza el cambio solo si todavía coincide.

Resolví un `IndentationError` en los campos del modelo y un `ImportError` porque las vistas aún importaban el formulario anterior. Al actualizar las vistas y corregir la indentación, `check`, las migraciones y los tests funcionaron.

| Commit | Aporte |
| --- | --- |
| `055f74a` | Modelo Pedido, migración y admin. |
| `8395f29` | Servicios con las reglas de negocio. |
| `67a23e4` | Toma de pedidos y vista de Cocina. |
| `1b27a18` | Pruebas de Pedidos. |
| `6b6e204` | Rechazo de platos pausados antes del envío. |
| `8a44db0` | Comprobación del estado de partida antes de avanzar. |

El PR #11 quedó integrado el 16/12. Para continuar con la cuenta de cada grupo, solicité a Camila incorporar `Mesa.ocupada_desde` (PR #12). Por su parte, Santiago implementó la Carta personalizada, los precios históricos y el comando de carga de datos (PR #14 y #15); estas ampliaciones se detallan en su sección.

### 4. Cuenta de la mesa (PR #16)

En el [PR #16](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/16) desarrollé `pedidos:cuenta`. La pantalla muestra cada plato, cantidad, precio aplicado, subtotal, estado y el total de la mesa para que el mozo sepa qué cobrar. Avisa si quedan pedidos sin entregar.

En esa etapa la cuenta consultaba `Mesa.ocupada_desde` para seleccionar los pedidos creados durante la visita actual. Al liberar la mesa y sentar a otro grupo, la cuenta comenzaba de cero. Los servicios `pedidos_de_la_visita`, `total` y `cuenta_de_la_mesa` centralizaron este cálculo. Añadí el enlace «Ver la cuenta de Mesa N» en la toma de pedido y el acceso desde Cocina.

Santiago encontró dos casos a corregir durante la revisión:

- Si faltaba el importe histórico de un pedido, la cuenta debía indicar que estaba incompleta y mostrar «Total parcial».
- El enlace «Ver cuenta actual» debía aparecer únicamente en pedidos de la ocupación actual y no en los de visitas anteriores.

Implementé ambos cambios y agregué pruebas. La versión inicial del PR informó 139 tests aprobados (seis nuevos de la cuenta). Tras las correcciones, el resultado que compartí fue de 144 tests aprobados.

| Commit | Aporte |
| --- | --- |
| `a7e5ad3` | Cuenta de la mesa. |
| `f4de80b` | Pruebas de la cuenta. |
| `691e8c8` | Cuenta incompleta ante un importe faltante. |
| `ba2a66d` | Enlace de cuenta únicamente para la ocupación actual. |

El PR se integró el 16/12 a las 23:24, hora argentina. Camila incorporó después el acceso y el resumen en el Salón (PR #19). El criterio de identificación de visitas fue reforzado por Santiago en el PR #23, que se explica en su parte.

### 5. Cocina por mesa y platos pausados en la Carta (PR #18)

En el [PR #18](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/18) amplié Cocina para mostrar tarjetas agrupadas por mesa y estado. Agregué `comandas_por_mesa()` y la vista `avanzar_grupo` mediante POST. Cada grupo ofrece el botón correspondiente: «Pasar a preparación», «Marcar listo» o «Entregar».

La tarjeta muestra el tiempo de espera (amarillo desde 10 minutos y rojo desde 15), el aviso de alergia informada y el enlace correspondiente a la cuenta actual. Los estilos específicos se encuentran en `pedidos/static/pedidos/cocina.css`.

En la Carta del mozo implementé la presentación de los productos pausados en gris, con la leyenda «No disponible» y el aviso «Hoy no hay: …». El formulario impide agregarlos. La fuente de disponibilidad es la app Platos, no un segundo catálogo en Pedidos.

Además, corregí los mensajes de avance grupal para que distingan «1 plato pasó» de «N platos pasaron» y muestren el estado correcto. En esta etapa no se modificó el modelo ni hubo migraciones nuevas.

Antes de trabajar, utilicé `git fetch origin && git merge origin/main`. Al intentar aplicar el parche desde Descargas, macOS devolvió `Operation not permitted`; lo copié temporalmente al proyecto, lo apliqué y después retiré ese archivo del árbol antes de subir.

| Commit | Aporte |
| --- | --- |
| `74481a5` | Cocina agrupada por mesa y Carta con platos pausados. |
| `0e47ac4` | Pruebas de Cocina por mesa, aviso del grupo y Carta. |

`check` no encontró errores y no se generaron migraciones. La suite informó 177 pruebas ejecutadas con dos salteadas, condicionadas a las nuevas funciones de disponibilidad de Platos. El PR fue integrado el 17/12. La corrección posterior de Santiago en el PR #23 distinguió además las visitas de una misma mesa, conservando mi diseño y las funciones de avance.

### 6. Coordinación entre módulos y cierre

Para completar las pruebas de platos pausados, colaboré en la implementación de los servicios de Platos en el PR #21. También agregué la prueba del panel de Inicio al PR #20. El detalle de cada cambio y sus commits está registrado una sola vez, en las secciones de Nicolás y Santiago, con mi autoría identificada.

El PR #20 informó 186 pruebas aprobadas. En el PR #21 se ejecutaron 199 pruebas correctamente, sin casos salteados: las dos pruebas que dependían de los servicios de Platos quedaron habilitadas y aprobadas. La auditoría final verifica la versión integrada posterior.

Al 18/12 los tres PR de mi módulo (#11, #16 y #18) estaban integrados. Mi aporte comprende el flujo desde la mesa hasta Cocina, las reglas de negocio y transiciones, la cuenta y las mejoras de colaboración descritas.

## Auditoría transversal y validación de entrega — 18 de diciembre de 2026

**Coordinación:** Santiago Gomez. **Repositorio:** [CornerUp!](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02). Esta comprobación se refiere al código integrado, no a una suma de pruebas de ramas individuales.

### 1. Primera revisión y correcciones

En la revisión inicial realizada con `validar-entrega-django` se analizó `main` en `9dd0ac387d6dac9411fb7c8f001ba8fae3b07d0f` (PR #22) en una copia temporal; en ese momento la copia de trabajo de Santiago estaba desactualizada y tenía modificaciones locales.

`check`, las migraciones, la carga de datos y los 199 tests de esa revisión funcionaron. También se comprobó mediante el cliente HTTP de Django el CRUD de Mesas y Platos, el alta, listado y detalle de Pedidos, las opciones de la carta, el aviso de alergia, los estados de Cocina y la cuenta. Sin embargo, las pruebas adicionales revelaron problemas que la suite todavía no cubría.

| Hallazgo reproducido en `9dd0ac3` | Corrección incorporada en el PR #23 |
| --- | --- |
| Tres ocupaciones sucesivas de una mesa generaban dos tarjetas; avanzar una tarjeta histórica alteraba pedidos de dos visitas. | Identidad de visita persistida en Pedido y validación de avance grupal, con dos tests de regresión. |
| El admin permitía crear un pedido en una mesa cerrada y asignar directamente el estado Entregado. | Validaciones en `PedidoAdminForm` y restricción de edición de relaciones y estados, con tres tests. |
| README sin responsabilidades y reglas de negocio explícitas. | README actualizado con integrantes, funcionalidades, reglas, instalación, demostración y pruebas. |
| La carga de demostración solo prepara la Carta. | El README explica el recorrido manual; la carga automática de mesas y pedidos se mantiene como mejora futura. |

### 2. Nueva verificación del código integrado

La revisión posterior confirmó que el [PR #23](https://github.com/Santiago-Gomez14/pedidos-restaurante-tup13-g02/pull/23) estaba integrado en `main`. La comparación remota entre el commit de la rama `3a0fcb2f094493d7975bba6ee66e4392d6ab591b` y el merge `2ae4af9d778c68f54158aa0d22101f94114f6935` mostró cero archivos diferentes. Por eso se exportó el primero a una copia temporal independiente y se ejecutó allí la validación con Python 3.14.7 y Django 5.2.19, sin modificar la copia de trabajo o la base de datos del equipo.

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --noinput
python manage.py test
python manage.py cargar_demo
python manage.py cargar_demo
```

| Comprobación | Resultado de la versión final |
| --- | --- |
| Configuración de Django | System check identified no issues (0 silenced). |
| Migraciones pendientes de generar | No changes detected. |
| Migraciones en una base SQLite vacía | Todas aplicadas correctamente, incluida `pedidos.0003_pedido_ocupada_desde`. |
| Suite completa | **204 tests ejecutados en 5,936 segundos; OK, sin fallos ni pruebas salteadas.** |
| Primera carga de demostración | 115 platos creados; 1.102 opciones de personalización. |
| Segunda carga | 0 platos nuevos, 115 conservados y 1.102 opciones en total, sin duplicación. |
| Actualización desde Pedidos 0002 a 0003 | En una segunda base temporal se conservaron los dos pedidos de prueba; la visita actual se recuperó, la histórica conservó su dato desconocido sin inventar información, surgieron dos tarjetas distintas y la cuenta incluyó solo el pedido actual. |

Los cinco tests nuevos ejecutados en la suite comprueban que tres visitas de la misma mesa mantienen comandas separadas, que no es posible avanzar una selección mezclada y que las altas y ediciones del admin respetan la mesa, el plato, el precio, la ocupación y el orden de estados.

### 3. Cumplimiento de los requisitos de la cátedra

| Requisito | Evidencia |
| --- | --- |
| CRUD de las dos entidades base | Mesas y Platos: alta, listado, detalle, modificación y baja, con protección del historial. |
| Alta, consulta y detalle de las operaciones | Pedidos con creación y consulta, comandas de Cocina, estados y cuenta. |
| Plantilla base, herencia, menú y mensajes | `templates/base.html`, navegación incluida y mensajes de Django; tests de Inicio. |
| Validaciones de modelo | Validadores de campo y `clean()` de las entidades, relaciones y restricciones del dominio. |
| Reglas de negocio en servicios | `mesas/servicios.py`, `platos/servicios.py` y `pedidos/servicios.py`, con controles de ocupación, disponibilidad y avance. |
| Mínimo de 15 tests | 204 pruebas aprobadas en la versión final. |
| Comando de carga | `cargar_demo`, verificado con ejecución repetida. |
| Panel de administración | Modelos registrados y controles de alta y avance de Pedidos en el administrador. |
| Restricción de JavaScript propio | Soluciones con Django Templates, CSS y formularios. En la primera auditoría no se encontraron scripts propios. |
| README | Actualizado con la información de instalación, integrantes, responsabilidades, entidades, reglas y pruebas. |

La inspección visual de todas las pantallas en un navegador y en un celular real sigue siendo una comprobación manual recomendada. Durante la primera auditoría no fue posible abrir el servidor temporal en el navegador; sí existían las comprobaciones manuales de los integrantes y pruebas con el cliente HTTP de Django. La nueva validación se concentró en migraciones, datos y pruebas de regresión, no en una nueva auditoría visual.

### 4. Guía breve para la demostración

1. Ejecutar la instalación y las migraciones según el README, cargar la Carta con `cargar_demo` e iniciar el servidor.
2. Mostrar el panel de Inicio y explicar la función del menú de navegación y los mensajes de Django.
3. En Salón, crear una mesa si la base está vacía, ubicar clientes y mostrar su estado y la posibilidad de liberarla.
4. Consultar la Carta, filtrar por categoría o nombre y mostrar que un plato pausado no puede agregarse a un pedido.
5. Desde la mesa ocupada, tomar un pedido, personalizar una línea y mostrar el resumen antes de confirmar.
6. En Cocina, visualizar la comanda de la visita, sus indicaciones y el avance de estados. Volver a la cuenta de la mesa para comprobar el total.
7. Mostrar brevemente el admin y el resultado de las pruebas. Para una demostración de los avisos, usar datos ficticios.

### 5. Estado y entrega

**Documentación grupal consolidada. Validación técnica satisfactoria de la versión `2ae4af9`: 204 pruebas aprobadas y los hallazgos reproducidos de la primera auditoría corregidos.** Se mantiene como recomendación la revisión visual final en distintos tamaños y la preparación de una mesa para la demostración.

La entrega anterior de la cátedra está en [PROYECTOS/CORNERUP_TUP13_G02](https://github.com/TUP-UTN-FRLP/05-programacion-2/tree/main/PROYECTOS/CORNERUP_TUP13_G02), incorporada mediante el PR #112. El siguiente paso de publicación es actualizar esa carpeta con la versión final del grupo, incluyendo este documento si corresponde, sin incluir el entorno virtual, bases locales, archivos de caché ni configuraciones privadas. La consolidación de este documento no realiza un nuevo push, PR o entrega a la cátedra.

Como mejoras futuras quedan la generación de mesas y pedidos de demostración, el historial de cuentas por visita y otras ampliaciones del sistema, como vistas diferenciadas por rol. Estas no se presentan como funcionalidades implementadas.

