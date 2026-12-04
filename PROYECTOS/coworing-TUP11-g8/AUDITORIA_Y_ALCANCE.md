# Informe de Auditoría de Software, Seguridad y Alcance Arquitectónico — NexoWork Coworking

- **Proyecto auditado:** `coworing-TUP11-g8` (NexoWork Hub — Sistema de Gestión de Coworking)
- **Marco normativo obligatorio:** `reglas_del_proyecto_nexowork.md` (Programación 2 — UTN FRLP)
- **Stack tecnológico:** Python 3 + Django (Arquitectura Monolítica MVT) + SQLite3 + Bootstrap 5
- **Alcance auditado:** `core_coworking/`, `base/`, `usuarios/`, `espacios/`, `peticiones/` y `templates/` *(excluyendo `migrations/` y archivos estáticos, conforme a las directrices de auditoría)*.
- **Modalidad:** Auditoría estática de arquitectura, reglas de negocio y seguridad (*cero modificaciones sobre archivos `.py` o `.html` existentes*).

---

## 1. Alcance y Funcionamiento Actual del Sistema

### 1.1 Propósito del Sistema NexoWork
**NexoWork** es una plataforma web monolítica diseñada para centralizar la operación diaria, comercial e institucional de una sede de espacios de trabajo colaborativo (*NexoWork Espacios Profesionales S.A.*). Su objetivo funcional actual abarca cuatro ejes operativos:

1. **Presencia institucional y catálogo público:** Exposición de la identidad corporativa de la sede (nombre comercial, eslogan, propuesta de valor y horarios de atención) junto con la oferta física de puestos flexibles (*hot desks*), oficinas privadas, salas de reuniones y auditorios.
2. **Consulta de disponibilidad horaria:** Visualización pública en grilla por día y franjas de 1 hora del estado de ocupación de cada espacio habilitado (*Libre*, *Solicitud pendiente* o *Reservado*).
3. **Gestión de solicitudes, reservas y consultas:** Canal formal para que los miembros registrados soliciten alquileres por hora o envíen consultas operativas/comerciales, y para que el personal administrativo emita dictámenes auditables (*Aceptada* o *Denegada*) o registre reservas directas en nombre de usuarios.
4. **Administración jerárquica de identidades e inventario:** Control escalonado en tres niveles de privilegio para el alta/baja de cuentas de usuarios y personal de *staff*, la administración del catálogo físico de salas y la edición de los textos institucionales de portada.

---

### 1.2 Arquitectura Monolítica MVT y Enrutamiento Modular
El sistema implementa el patrón **Model-View-Template (MVT)** puro de Django, donde la lógica de dominio, el control de acceso, las consultas relacionales sobre SQLite3 (`core_coworking/settings.py:81-86`) y la composición de vistas se ejecutan en el servidor:

- **Configuración central (`core_coworking/`):**
  - `core_coworking/settings.py`: Registra las cuatro aplicaciones de dominio (`base`, `usuarios`, `espacios`, `peticiones` en las líneas `31-35`), declara el modelo de identidad `AUTH_USER_MODEL = 'usuarios.CustomUser'` (línea `89`), centraliza el directorio de plantillas en `BASE_DIR / 'templates'` (línea `65`) y define las rutas de ciclo de sesión (`LOGIN_URL`, `LOGIN_REDIRECT_URL`, `LOGOUT_REDIRECT_URL` en las líneas `92-94`).
  - `core_coworking/urls.py:10-16`: Actúa como despachador raíz con aislamiento por `namespace`:
    - `/django-admin/` → Panel administrativo nativo de Django (`admin.site.urls`), desplazado deliberadamente de `/admin/` para evitar colisiones con la gestión propia del negocio.
    - `/` → `base.urls` (`namespace='base'`).
    - `/usuarios/` → `usuarios.urls` (`namespace='usuarios'`).
    - `/espacios/` → `espacios.urls` (`namespace='espacios'`).
    - `/peticiones/` → `peticiones.urls` (`namespace='peticiones'`).
- **Capa de presentación (`templates/`):** Basada en herencia desde `templates/base.html` y componentes parciales reutilizables (`templates/parciales/_navbar.html`, `_mensajes.html`, `_footer.html`, `_paginacion.html`), estilizada con Bootstrap 5.3 vía CDN y hojas CSS locales.

---

### 1.3 Mapa de Aplicaciones, Modelos e Interconexión del Dominio

```mermaid
erDiagram
    CustomUser ||--o{ CustomUser : "creado_por (PROTECT)"
    CustomUser ||--o{ Peticion : "solicitante (PROTECT)"
    CustomUser ||--o{ Peticion : "evaluado_por (PROTECT)"
    EspacioTrabajo ||--o{ Peticion : "espacio (PROTECT)"

    ConfiguracionEmpresa {
        int id PK
        string nombre_comercial
        string razon_social
        string cuit UK
        string eslogan_bienvenida
        text descripcion_institucional
        time hora_apertura
        time hora_cierre
        bool activa
    }

    CustomUser {
        int id PK
        string username UK
        string email UK
        string dni UK
        int nivel_jerarquia "1=Usuario, 2=Admin, 3=Superadmin"
        string legajo_staff UK "ADM-XXXX / SUP-XXXX"
        string codigo_seguridad_staff
        int creado_por_id FK
        bool is_active
        bool is_staff
        bool is_superuser
    }

    EspacioTrabajo {
        int id PK
        string codigo UK "SALA/OFI/BOX/AUD-X00"
        string nombre
        string tipo
        int piso
        int capacidad
        decimal tarifa_hora
        string equipamiento
        bool disponible
    }

    Peticion {
        int id PK
        int solicitante_id FK
        int espacio_id FK "nullable"
        int evaluado_por_id FK "nullable"
        string tipo
        string asunto
        text descripcion
        date fecha_solicitada
        time hora_inicio "nullable"
        int horas "nullable"
        int cantidad_personas
        string estado "PENDIENTE/ACEPTADA/DENEGADA/CANCELADA"
        string observacion_resolucion
    }
```

#### Detalle de acoplamiento y responsabilidades por aplicación:
1. **`base` (Configuración Institucional y Portada):**
   - **Modelo `ConfiguracionEmpresa` (`base/models.py:17-95`):** Modela los datos legales y operativos de la empresa propietaria. Su método de clase `ConfiguracionEmpresa.vigente()` (`base/models.py:80-82`) provee la configuración activa al resto del proyecto:
     - `espacios/views.py:142-145` la consume para acotar las franjas horarias de `disponibilidad` entre `hora_apertura` y `hora_cierre`.
     - `peticiones/models.py:229-233` la consume en `Peticion._validar_reserva()` para rechazar solicitudes fuera del horario de atención de la sede.
     - `base/views.py:59-60` combina `ConfiguracionEmpresa` con hasta 6 instancias habilitadas de `EspacioTrabajo` para renderizar la portada pública (`templates/base/landing.html`).
   - **Comando `cargar_demo` (`base/management/commands/cargar_demo.py`):** Orquesta las cuatro apps creando la configuración empresarial, 4 espacios físicos, cuentas de los 3 niveles jerárquicos y peticiones de ejemplo.

2. **`usuarios` (Identidad, Autenticación, Autorización y Jerarquía):**
   - **Modelo `CustomUser(AbstractUser)` (`usuarios/models.py:26-256`):** Extiende el modelo estándar con unicidad en `email` y `dni`, atributos profesionales, `nivel_jerarquia` (`NivelJerarquia`: `1`, `2`, `3`), credenciales administrativas (`legajo_staff`, `codigo_seguridad_staff`) y trazabilidad de alta mediante `creado_por` (`ForeignKey('self', on_delete=models.PROTECT)`, `usuarios/models.py:93-100`).
   - **Sincronización e invariantes en `clean()` (`usuarios/models.py:162-227`):** Fuerza automáticamente `is_staff` e `is_superuser` según `nivel_jerarquia`, impide que un Nivel 1 posea legajo o código de *staff*, exige ambos campos para Nivel 2 y Nivel 3, y verifica que `creado_por` respete `validar_jerarquia_creacion` (`usuarios/validadores.py:50-72`).
   - **Guardas transversales (`usuarios/decorators.py:14-131`):** Exporta `@requiere_usuario_autenticado`, `@requiere_nivel_administrador` y `@requiere_nivel_superadministrador`, consumidos por vistas de `base`, `usuarios`, `espacios` y `peticiones`.

3. **`espacios` (Catálogo e Inventario Físico):**
   - **Modelo `EspacioTrabajo` (`espacios/models.py:18-90`):** Define cada unidad física con código normalizado (`SALA-X00`, `OFI-X00`, `BOX-X00`, `AUD-X00`), categoría (`PUESTO_FLEX`, `OFICINA_PRIVADA`, `SALA_REUNIONES`, `AUDITORIO`), piso, capacidad máxima, tarifa por hora y estado `disponible`. Valida coherencia entre categoría y capacidad (máx. 4 personas en puesto flex; mín. 10 en auditorio en `espacios/validadores.py:20-33`).
   - **Integración con `peticiones`:** Utiliza la relación inversa `peticiones_asociadas` para mostrar métricas de uso en el gestor (`espacios/views.py:39-41`), impedir borrados físicos de salas con historial (`espacios/views.py:90-101`) y cruzar reservas `ACEPTADAS` y `PENDIENTES` en la grilla diaria (`espacios/views.py:148-183`).

4. **`peticiones` (Motor de Reservas, Consultas y Espacio de Trabajo Administrativo):**
   - **Modelo `Peticion` (`peticiones/models.py:31-320`):** Entidad transaccional central que enlaza `solicitante` (`CustomUser`), `espacio` opcional (`EspacioTrabajo`) y `evaluado_por` opcional (`CustomUser`), las tres con `on_delete=models.PROTECT`.
   - **Reglas de dominio:** Calcula dinámicamente `hora_fin` (`peticiones/models.py:150-161`) y `precio_estimado` (`peticiones/models.py:164-168`), detecta colisiones horarias contra reservas `ACEPTADAS` (`reservas_superpuestas`, líneas `180-191`), encapsula el dictamen administrativo en `resolver()` (líneas `268-296`) y el desistimiento del usuario en `cancelar()` (líneas `298-309`).
   - **Concentrador administrativo (`peticiones/views.py:41-120`):** Construye el contexto unificado de los paneles de Nivel 2 y Nivel 3 integrando bandejas de `Peticion`, formularios de alta jerárquica de `usuarios` (`CreacionUsuarioJerarquicoForm`), reservas administrativas directas (`ReservaAdministrativaForm`) y accesos hacia `espacios` y `base`.

---

### 1.4 Flujo Operativo Completo y Matriz de Permisos de los 3 Roles

#### Autenticación y Derivación Inicial (Implementación Actual)
En el estado actual del código, los tres roles ingresan a través del mismo formulario `/usuarios/acceso/` (`usuarios/views.py:70-97`) autenticándose únicamente con **correo electrónico y contraseña** (`LoginUsuarioComunForm`, `usuarios/forms.py:16-71`). Tras iniciar sesión, `_redireccionar_despues_de_autenticar` (`usuarios/views.py:57-66`) valida si existe un destino interno seguro en `next` (`url_has_allowed_host_and_scheme`) o delega en `redireccion_post_login` (`usuarios/views.py:38-55`) para redirigir según el rol:

| Rol de Negocio | Constante Interna (`NivelJerarquia`) | Flags Django (`is_staff` / `is_superuser`) | Ruta Principal tras Login | Decorador Requerido |
| :--- | :--- | :--- | :--- | :--- |
| **Usuario** | `NIVEL_1_COMUN = 1` | `False` / `False` | `/usuarios/panel/` (`usuarios:panel_usuario`) | `@requiere_usuario_autenticado` / `@login_required` |
| **Administrador** | `NIVEL_2_ADMIN = 2` | `True` / `False` | `/peticiones/dashboard/` (`peticiones:dashboard_admin`) | `@requiere_nivel_administrador` |
| **Superadministrador** | `NIVEL_3_SUPERADMIN = 3` | `True` / `True` | `/peticiones/dashboard/superadministrador/` (`peticiones:dashboard_superadmin`) | `@requiere_nivel_superadministrador` |

#### Flujo detallado por rol:
1. **Usuario (`NIVEL_1_COMUN`):**
   - **Registro y navegación pública:** Puede explorar la portada (`/`), consultar la grilla horaria (`/espacios/disponibilidad/`) y crear autónomamente su cuenta en `/usuarios/registro/` (`RegistroUsuarioComunForm.save()` fuerza `NIVEL_1_COMUN` y anula privilegios de *staff* en `usuarios/forms.py:133-143`).
   - **Operación en su Espacio de trabajo (`/usuarios/panel/`):** Puede enviar peticiones o consultas mediante `PeticionUsuarioForm` (`usuarios/views.py:146-163`), hacer seguimiento de sus propias solicitudes (`mis_peticiones`) y cancelar aquellas que permanezcan en estado `PENDIENTE` (`POST /peticiones/cancelar/<id>/`, `peticiones/views.py:249-260`).
   - **Solicitud directa de alquiler (`/peticiones/reservar/<espacio_id>/`):** Desde el catálogo o desde una franja libre no vencida de la grilla de disponibilidad, puede solicitar el alquiler de un espacio habilitado (`solicitar_reserva`, `peticiones/views.py:123-169`, que bloquea a cuentas de *staff* para que las solicitudes provengan solo de cuentas de Usuario).
   - **Restricciones:** Tiene denegado el acceso a cualquier vista decorada con `@requiere_nivel_administrador` o `@requiere_nivel_superadministrador` (es redirigido a `usuarios:panel_usuario` con mensaje de error) y no puede ingresar a `/django-admin/`.

2. **Administrador (`NIVEL_2_ADMIN`):**
   - **Operación sobre peticiones y reservas (`/peticiones/dashboard/`):** Accede a métricas globales, crea reservas ya confirmadas (`ACEPTADA`) a nombre de usuarios activos de Nivel 1 (`POST /peticiones/reservas/crear/`, `peticiones/views.py:172-211`), evalúa solicitudes `PENDIENTE` aceptándolas o denegándolas con observación (`POST /peticiones/resolver/<id>/`, `peticiones/views.py:214-246`) y filtra el historial paginado de peticiones.
   - **Gestión acotada de usuarios:** Desde el formulario jerárquico (`POST /usuarios/gestion/crear/`, `usuarios/views.py:176-199`) solo puede dar de alta cuentas de **Usuario** (Nivel 1), ya que `CreacionUsuarioJerarquicoForm` (`usuarios/forms.py:207-212` y `220-224`) limita las opciones a Nivel 1, deshabilita los campos de *staff* y rechaza cualquier otro nivel en `clean()`. En el padrón (`/usuarios/gestion/eliminar/<id>/`), `puede_gestionar_usuario()` (`usuarios/models.py:151-152`) le permite eliminar únicamente cuentas de Nivel 1 y bloquea toda acción sobre otros Administradores (Nivel 2), Superadministradores (Nivel 3) o sobre sí mismo.
   - **Gestión de inventario físico (`/espacios/gestion/`):** Puede listar, crear, editar, habilitar/deshabilitar y eliminar espacios físicos sin peticiones asociadas (`espacios/views.py:36-109`).
   - **Restricciones:** No puede acceder al panel exclusivo `/peticiones/dashboard/superadministrador/`, ni editar la bienvenida institucional en `/editar-bienvenida/` (`base/views.py:68`), ni crear o dar de baja cuentas de Nivel 2 o Nivel 3. *(Nota: si intenta entrar a `/usuarios/panel/`, `usuarios/views.py:143-144` lo redirige a su propio panel administrativo).*

3. **Superadministrador (`NIVEL_3_SUPERADMIN`):**
   - **Hereda todas las capacidades operativas del Administrador** (al evaluar `tiene_acceso_administrativo == True` en `usuarios/models.py:127-132`), operando desde `/peticiones/dashboard/superadministrador/` (`templates/peticiones/dashboard_superadmin.html`, que extiende `dashboard_admin.html`).
   - **Gobierno jerárquico superior:** Puede dar de alta tanto **Usuarios** (Nivel 1) como **Administradores** (Nivel 2) asignándoles `legajo_staff` y `codigo_seguridad_staff` (`usuarios/forms.py:202-206`). Puede eliminar Usuarios (Nivel 1) y **dar de baja Administradores (Nivel 2)** mediante desactivación lógica (`is_active = False` en `usuarios/views.py:225-227`) para preservar la integridad histórica de las peticiones evaluadas y usuarios creados por ese operador. Por diseño (`usuarios/models.py:145-158`), tampoco puede eliminarse a sí mismo ni a otros Superadministradores desde el gestor web.
   - **Gobierno institucional exclusivo:** Es el único rol autorizado por `@requiere_nivel_superadministrador` para modificar `nombre_comercial`, `eslogan_bienvenida` y `descripcion_institucional` en `/editar-bienvenida/` (`base/views.py:68-93`). Posee además control total en `/django-admin/` (`is_superuser = True`).

---

## 2. Auditoría de Seguridad y Cumplimiento de Reglas

### 2.1 Verificación Punto por Punto frente a `reglas_del_proyecto_nexowork.md`

| Regla / Criterio Obligatorio | Estado | Evidencia Técnica (Archivo y Línea Exacta) |
| :--- | :---: | :--- |
| **1.1 Arquitectura MVT y prohibición de Node/SPA (`React`, `Vue`, `TypeScript`, `package.json`, etc.)** | **CUMPLE** | Todo el renderizado ocurre en Django Templates con herencia `{% extends 'base.html' %}` y Bootstrap 5.3 (`templates/base.html:16`). No existen `package.json`, `tsconfig.json` ni frameworks SPA. |
| **1.2 Sin JavaScript innecesario (priorizar flujos nativos `GET`/`POST`)** | **INCUMPLE** | 1) `templates/base.html:38` carga globalmente `<script src="{% static 'js/interacciones.js' %}"></script>`.<br>2) `templates/peticiones/reservar_espacio.html:64-81` inyecta un bloque `<script>` inline para calcular precios estimados en el cliente.<br>3) `templates/espacios/disponibilidad.html:16` usa JS inline `onchange="this.form.submit()"`.<br>4) `templates/usuarios/panel_usuario.html:196` usa `onsubmit="return confirm(...)"` en lugar de una vista de confirmación MVT en servidor. |
| **2. Estructura modular por app y desplazamiento de `/django-admin/`** | **CUMPLE** | `core_coworking/urls.py:11` desplaza el admin nativo a `'django-admin/'`. Las 4 apps (`base`, `usuarios`, `espacios`, `peticiones`) separan `models.py`, `forms.py`, `views.py`, `urls.py`, `admin.py` y `validadores.py`. |
| **3.1 `AUTH_USER_MODEL = 'usuarios.CustomUser'` (`AbstractUser`)** | **CUMPLE** | Configurado en `core_coworking/settings.py:89` e implementado heredando de `AbstractUser` en `usuarios/models.py:26`. |
| **3.2 Claves foráneas con `on_delete=models.PROTECT`** | **INCUMPLE EN VISTA (Bypass)** | Aunque las 4 `ForeignKey` en modelos declaran `on_delete=models.PROTECT` (`usuarios/models.py:95`, `peticiones/models.py:56, 62, 117`), la vista `eliminar_usuario_jerarquico` ejecuta `usuario_objetivo.peticiones_realizadas.all().delete()` en `usuarios/views.py:235` antes de `usuario_objetivo.delete()`, **simulando un borrado en cascada manual** que destruye el historial protegido de reservas/peticiones. |
| **3.3 Expresiones regulares y reglas aisladas en `validadores.py`** | **CUMPLE** | Separadas correctamente en `base/validadores.py:11-30`, `usuarios/validadores.py:12-72`, `espacios/validadores.py:13-39` y `peticiones/validadores.py:12-63`. |
| **3.4 Validación en 3 capas (`models`/`forms`, `clean()` y `self.full_clean()` en `save()`)** | **CUMPLE (con observación)** | Los 4 modelos sobrescriben `clean()` e invocan `self.full_clean()` antes de `super().save()`: `base/models.py:84-92`, `usuarios/models.py:162-250`, `espacios/models.py:78-87` y `peticiones/models.py:243-266, 311-314`. *(Ver inconsistencia con `update_fields` en sección 2.4).* |
| **3.5 Clase `Meta` (`verbose_name`, `verbose_name_plural`, `ordering`), `__str__` con f-strings y docstrings** | **CUMPLE** | Presente en `ConfiguracionEmpresa` (`base/models.py:74-77, 94-95`), `CustomUser` (`usuarios/models.py:106-109, 252-256`), `EspacioTrabajo` (`espacios/models.py:73-76, 89-90`) y `Peticion` (`peticiones/models.py:139-142, 316-320`). |
| **3.6 Optimización ORM (`.select_related()` / `.prefetch_related()` sin consultas N+1)** | **INCUMPLE PARCIALMENTE** | Aunque varias vistas usan `.select_related()`, en `templates/peticiones/dashboard_admin.html:166` se invoca `peticion.reservas_superpuestas` dentro de un bucle `{% for %}`, disparando una consulta SQL adicional (`peticiones/models.py:184-190`) por cada petición pendiente con horario (**problema N+1**). |
| **4.1 Acceso multi-credencial obligatorio para Administrador (`ADM-XXXX`) y Superadministrador (`SUP-XXXX`)** | **INCUMPLE (Crítico)** | `usuarios/views.py:70-97` y `usuarios/forms.py:16-71` implementan un login único solo por `email` y `password`. No existe formulario multi-credencial para Staff (no se validan `username`, `dni`, `legajo_staff` ni `codigo_seguridad_staff` al iniciar sesión). Tampoco se valida que Nivel 2 use prefijo `ADM-` y Nivel 3 `SUP-` (`usuarios/validadores.py:33-37` y `usuarios/models.py:196-220`). |
| **4.2 Uso estricto de decoradores de `usuarios/decorators.py` en todos los endpoints protegidos** | **INCUMPLE PARCIALMENTE** | `peticiones/views.py:10, 123, 249` usa `@login_required` nativo de Django en `solicitar_reserva` y `cancelar_peticion` en lugar de `@requiere_usuario_autenticado`. `usuarios/views.py:38` (`redireccion_post_login`) carece de decorador. |
| **5.1 Prohibido mostrar niveles numéricos (`Nivel 1/2/3`) y prohibido `"Usuario Común"` en frontend y `messages`** | **INCUMPLE** | 1) `CustomUser.__str__()` (`usuarios/models.py:252-256`) concatena `get_nivel_jerarquia_display()`, que devuelve `'Nivel 1 - Usuario Común'` (`usuarios/models.py:35`), y se renderiza literalmente en el `<select>` de `solicitante` de `ReservaAdministrativaForm` en `templates/peticiones/dashboard_admin.html:93` (`peticiones/forms.py:74-78`).<br>2) Los mensajes de `ValidationError` en `usuarios/models.py:183, 188, 199, 206, 218, 225`, `usuarios/validadores.py:64, 69-71` y `peticiones/validadores.py:35` contienen `"Nivel 1"`, `"Nivel 2"`, `"Nivel 3"` y `"Usuario Común"`, y las vistas `usuarios/views.py:195-197` y `peticiones/views.py:198, 242` los inyectan directamente en `messages.error` visibles al usuario. |
| **5.2 Prohibido `"Dashboard"` — uso exclusivo de `"Espacio de trabajo"`** | **INCUMPLE PARCIALMENTE** | `templates/peticiones/dashboard_superadmin.html:3` y `:7` muestran `"Panel Superadministrador"` y `"Panel de Superadministrador"`; `templates/espacios/gestion_espacios.html:12` muestra `"Volver al panel"`. Además, las URLs expuestas al navegador mantienen `/peticiones/dashboard/` y `/peticiones/dashboard/superadministrador/` (`peticiones/urls.py:9-14`). |
| **5.3 Sin credenciales de ejemplo ni fichas de demostración en vistas públicas/login** | **CUMPLE (con observación)** | `templates/usuarios/acceso_usuario.html` no exhibe credenciales de prueba. Solo persisten textos institucionales por defecto hardcodeados en `templates/base/landing.html:32-48` y `base/views.py:31-49` cuando no hay `ConfiguracionEmpresa` cargada. |
| **6.1 Acceso directo al formulario de Staff aun con sesión de Usuario activa (reemplazo de sesión)** | **INCUMPLE** | No existe vista de login de Staff, y `usuarios/views.py:74-75` redirige inmediatamente fuera de `/usuarios/acceso/` si `request.user.is_authenticated` es `True`, impidiendo cambiar a una sesión administrativa sin cerrar sesión primero. |
| **6.2 Reservas directas sin categorías de petición** | **INCUMPLE** | `peticiones/models.py:37-45` conserva `TipoPeticion` con 5 categorías y `PeticionUsuarioForm` (`peticiones/forms.py:155`) renderiza el selector de categoría en `templates/usuarios/panel_usuario.html:59-63`. |
| **6.3 Flujo de reserva: pedir primero fecha de inicio y cantidad de personas, luego filtrar espacios disponibles** | **INCUMPLE** | El flujo actual está invertido: primero se elige un espacio en `templates/base/landing.html:133` o `templates/espacios/disponibilidad.html:53` (donde solo se filtra por `fecha` sin `cantidad_personas`, `espacios/views.py:135-194`) y luego se piden fecha, hora y asistentes en `/peticiones/reservar/<espacio_id>/` (`peticiones/views.py:125-169`). |
| **6.4 El Usuario puede editar y cancelar sus reservas desde su panel** | **INCUMPLE PARCIALMENTE** | Solo existe cancelación de peticiones `PENDIENTE` (`peticiones/views.py:249-260`). **No existe funcionalidad de edición de reservas** en vistas, rutas ni plantillas, ni cancelación de reservas ya aceptadas (`peticiones/models.py:302-305`). |
| **6.5 Envío automático de correo de confirmación al aceptar reserva (`django.core.mail`)** | **INCUMPLE** | Ausencia total de `django.core.mail` y de configuración SMTP/email en `core_coworking/settings.py`, `peticiones/models.py:268-296` y `peticiones/views.py:174-246`. |
| **6.6 Bandeja dedicada para consultas generales en el Espacio de trabajo** | **INCUMPLE PARCIALMENTE** | `templates/peticiones/dashboard_admin.html:113-211` unifica reservas y consultas en una sola tabla de aceptación/denegación sin espacio dedicado para gestión de consultas. |
| **7. Uso de `namespace` en rutas y `{% csrf_token %}` en todo formulario `POST`** | **CUMPLE** | Todas las llamadas a `{% url %}` y `redirect()` utilizan `namespace`, y los 12 bloques `<form method="post">` en `templates/` incluyen `{% csrf_token %}`. |

---

### 2.2 Hallazgos de Seguridad y Exposición de Datos Sensibles fuera de `.env`

#### [CRÍTICO-01] `SECRET_KEY` expuesta en código fuente, `DEBUG=True` por defecto y ausencia de carga de `.env`
- **Ubicación:** `core_coworking/settings.py:13-18`
- **Detalle:** El archivo de configuración no implementa lectura de archivo `.env` (no utiliza `python-dotenv` ni `django-environ`, ni existe plantilla `.env` en el proyecto) y define un fallback inseguro hardcodeado para `SECRET_KEY` (`'django-insecure-utn-frlp-prog2-coworking-2026-clave-academica'`, líneas `13-16`) junto con `DEBUG = True` por defecto (línea `18`).
- **Impacto:** Cualquier despliegue donde las variables no hayan sido exportadas manualmente en el entorno del sistema operativo se ejecutará en modo depuración (exponiendo trazas completas, rutas internas y variables locales ante errores) y con una clave criptográfica pública, comprometiendo la firma de sesiones, mensajes y tokens CSRF.

#### [ALTO-02] `ALLOWED_HOSTS = ['*']` indiscriminado
- **Ubicación:** `core_coworking/settings.py:20`
- **Detalle:** Se aceptan peticiones HTTP con cualquier encabezado `Host` sin validación por lista blanca desde variables de entorno.
- **Impacto:** Habilita ataques de *HTTP Host Header Injection*. Resulta especialmente sensible porque `usuarios/views.py:60-64` delega la validación de redirección post-login en `allowed_hosts={request.get_host()}`.

#### [ALTO-03] Supresión de `XFrameOptionsMiddleware` combinada con cookies `SameSite='None'` en producción (Clickjacking + CSRF Cross-Site)
- **Ubicación:** `core_coworking/settings.py:37-45` y `core_coworking/settings.py:55-58`
- **Detalle:** En la línea `44` se omitió `django.middleware.clickjacking.XFrameOptionsMiddleware`, y en las líneas `55-58` se configuró que cuando `DEBUG` es `False` (entorno productivo), tanto `SESSION_COOKIE_SAMESITE` como `CSRF_COOKIE_SAMESITE` pasen a `'None'`.
- **Impacto:** En producción, cualquier sitio atacante externo puede embeber las vistas administrativas de NexoWork dentro de un `<iframe>` invisible (*Clickjacking*) mientras el navegador del operador envía automáticamente sus cookies de sesión autenticada en contextos de terceros.

#### [ALTO-04] Almacenamiento, renderizado y hardcodeo en texto plano de `codigo_seguridad_staff` y contraseñas de demostración
- **Ubicación:**
  - `usuarios/models.py:86-92` y `usuarios/models.py:243-247`
  - `usuarios/forms.py:183-186`
  - `usuarios/admin.py:35`
  - `base/management/commands/cargar_demo.py:115, 125, 132, 142, 150, 165`
- **Detalle:**
  1. La credencial `codigo_seguridad_staff` se persiste en texto claro (`CharField` sin hash criptográfico), se captura en pantalla mediante un `forms.TextInput` común en lugar de `PasswordInput` (`usuarios/forms.py:183`) y se exhibe en texto plano en `/django-admin/` (`usuarios/admin.py:35`).
  2. El propio método `CustomUser.save()` (`usuarios/models.py:243-247`) inyecta credenciales fijas hardcodeadas (`dni = '10000000'`, `legajo_staff = 'SUP-0001'`, `codigo_seguridad_staff = 'SUPER-UTN-2026'`) en código productivo para superusuarios creados vía consola.
  3. El comando `cargar_demo.py` contiene contraseñas (`'Cowork2026!'`) y códigos administrativos (`'SUPER-UTN-2026'`, `'STAFF-2026'`) fijos en el repositorio en lugar de leerlos desde `.env`.

#### [MEDIO-05] Cierre de sesión vulnerable vía petición `GET` (Logout CSRF)
- **Ubicación:** `usuarios/views.py:256-262` y `templates/parciales/_navbar.html:45-47`
- **Detalle:** La vista `cerrar_sesion` declara `@require_http_methods(['POST', 'GET'])` y la barra de navegación dispara la acción mediante un enlace `<a href="{% url 'usuarios:cerrar_sesion' %}">`.
- **Impacto:** Un recurso externo malicioso (por ejemplo `<img src="https://sitio/usuarios/salir/">`) puede cerrar forzosamente la sesión activa de cualquier usuario o administrador sin verificación CSRF.

#### [MEDIO-06] Ausencia de protección contra fuerza bruta en el endpoint de acceso y activación frágil de `MD5PasswordHasher`
- **Ubicación:** `usuarios/views.py:70-97` y `core_coworking/settings.py:127-128`
- **Detalle:**
  1. `acceso_usuario` no implementa *rate limiting* ni bloqueo tras intentos fallidos consecutivos, riesgo agravado por la ausencia de verificación de las credenciales adicionales de Staff (`legajo_staff`, `dni`, `codigo_seguridad_staff`).
  2. En `core_coworking/settings.py:127-128`, la condición `if 'test' in sys.argv:` degrada el almacenamiento de contraseñas a `MD5PasswordHasher` ante la mera aparición del literal `'test'` en cualquier argumento del proceso Python.

---

### 2.3 Brechas de Permisos entre Roles y Vulnerabilidades de Lógica de Negocio

#### [CRÍTICO-07] Posible escalada de privilegios y evasión de reglas jerárquicas a través de `/django-admin/`
- **Ubicación:** `usuarios/models.py:194`, `usuarios/admin.py:8-40`, `base/admin.py:7-13`, `espacios/admin.py:7-13` y `peticiones/admin.py:7-23`
- **Detalle:** Al guardar cualquier Administrador (Nivel 2), `CustomUser.clean()` establece automáticamente `self.is_staff = True` (`usuarios/models.py:194`), habilitándole el inicio de sesión en `/django-admin/`. Ninguna de las clases `ModelAdmin` registradas sobrescribe `has_module_permission`, `has_change_permission`, `has_add_permission`, `has_delete_permission` ni `get_queryset` para imponer la jerarquía de NexoWork.
- **Impacto:** Si un Administrador (Nivel 2) recibe permisos de modelo o pertenencia a un grupo estándar en Django, desde `/django-admin/` puede:
  - Editar `nivel_jerarquia` e `is_superuser` en `CustomUserAdmin` (`usuarios/admin.py:25-40`) para **auto-promoverse a Superadministrador (Nivel 3)** o modificar cuentas de Nivel 3.
  - Leer `codigo_seguridad_staff` de Superadministradores.
  - Modificar `ConfiguracionEmpresa` (`base/admin.py:7-13`), facultad reservada exclusivamente al Superadministrador por la Regla 4.3.

#### [ALTO-08] Exposición de PII y credenciales parciales (`DNI` y `legajo_staff`) de Superadministradores ante Administradores (Nivel 2)
- **Ubicación:** `peticiones/views.py:57-75` y `templates/peticiones/dashboard_admin.html:340-363`
- **Detalle:** La función `_contexto_dashboard` carga el padrón completo `CustomUser.objects.select_related('creado_por')` sin filtrar niveles superiores cuando el operador en sesión es un Administrador (Nivel 2).
- **Impacto:** Un Administrador (Nivel 2) visualiza en la tabla `2B` los nombres de usuario, números de **DNI** y **legajos administrativos (`SUP-XXXX` y `ADM-XXXX`)** de todos los Superadministradores y colegas Administradores, filtrando factores que la Regla 4 define como parte de las credenciales de autenticación del Staff.

#### [ALTO-09] Destrucción del historial protegido al eliminar un Usuario (Evasión manual de `models.PROTECT` sin atomicidad)
- **Ubicación:** `usuarios/views.py:234-246` (en conflicto con `peticiones/models.py:54-58`)
- **Detalle:** Antes de ejecutar `usuario_objetivo.delete()`, la línea `235` invoca `usuario_objetivo.peticiones_realizadas.all().delete()` fuera de un bloque `transaction.atomic()`.
- **Impacto:**
  1. Anula la protección referencial `on_delete=models.PROTECT` exigida por la Regla 3, permitiendo que un Administrador (Nivel 2) borre todo el historial de reservas pasadas, facturación estimada y dictámenes emitidos por otros operadores o Superadministradores sobre ese usuario.
  2. Si `usuario_objetivo.delete()` falla posteriormente por `ProtectedError` en otra clave foránea (`creado_por` o `evaluado_por`), las peticiones del usuario ya habrán sido eliminadas permanentemente de la base de datos.

#### [MEDIO-10] Permisos excesivos del Administrador (Nivel 2) sobre el catálogo físico de espacios
- **Ubicación:** `espacios/views.py:36, 45, 57, 70, 82`
- **Detalle:** Todas las vistas de alta, edición de precios/capacidades, deshabilitación y **eliminación definitiva** (`eliminar_espacio`, líneas `82-109`) utilizan `@requiere_nivel_administrador`, equiparando al Nivel 2 con el Superadministrador sobre activos estructurales de la sede que no figuran dentro de las facultades del Nivel 2 en `reglas_del_proyecto_nexowork.md:45`.

#### [MEDIO-11] Condición de carrera (*Race Condition* / Overbooking) al confirmar reservas concurrentes
- **Ubicación:** `peticiones/models.py:180-191` y `peticiones/models.py:268-296`
- **Detalle:** La verificación de no superposición (`self.reservas_superpuestas()`) y el guardado posterior en `Peticion.resolver()` y `crear_reserva_administrativa()` se ejecutan sin `transaction.atomic()` ni bloqueo pesimista (`select_for_update()`).
- **Impacto:** Dos operadores administrativos que aprueben simultáneamente dos solicitudes solapadas para la misma sala y horario superarán ambos la validación en memoria y persistirán dos reservas `ACEPTADAS` superpuestas.

#### [MEDIO-12] Inconsistencias en validación de reservas según categoría y sobre espacios deshabilitados
- **Ubicación:** `peticiones/models.py:145-147`, `peticiones/models.py:197-215` y `peticiones/models.py:243-266`
- **Detalle:**
  1. **Reserva sin espacio ni validación de fecha pasada:** Si en `/usuarios/panel/` un Usuario envía `tipo = RESERVA_ESPACIO` dejando `espacio` vacío, `Peticion._validar_reserva()` (`peticiones/models.py:197-215`) omite exigir `hora_inicio`, `horas` y la validación de fecha no vencida, creando una "Reserva de Espacio" sin espacio ni horario e incluso con fechas en el pasado.
  2. **Bloqueo de agenda mediante consultas:** Si un Usuario elige `tipo = CONSULTA_GENERAL` (u otra categoría no reservable) pero completa `espacio`, `hora_inicio` y `horas`, `es_reserva_con_horario` retorna `True` (`peticiones/models.py:147`), bloqueando la sala en la grilla de disponibilidad (`espacios/views.py:148-154`) y en `reservas_superpuestas()` si es aceptada.
  3. **Aprobación sobre espacios deshabilitados:** Ni `Peticion.clean()` ni `Peticion.resolver()` verifican `self.espacio.disponible == True`, permitiendo confirmar reservas pendientes sobre salas clausuradas o deshabilitadas.

---

### 2.4 Inconsistencias Técnicas Adicionales Detectadas

1. **Riesgo de Error 500 por `self.full_clean()` no controlado en operaciones parciales:**
   - `usuarios/views.py:227` llama a `usuario_objetivo.save(update_fields=['is_active'])` al desactivar un Administrador, y `espacios/views.py:76` llama a `espacio.save()` en `alternar_disponibilidad`. Como ambos modelos ejecutan `self.full_clean()` incondicionalmente en `save()` (`usuarios/models.py:249`, `espacios/models.py:86`) y ninguna de las dos vistas captura `ValidationError`, cualquier registro histórico con formato legado provocará un error 500 al intentar desactivarlo.
2. **Colisión de `UNIQUE` en `createsuperuser` a partir del segundo superusuario:**
   - `usuarios/models.py:236-247` asigna valores fijos `dni = '10000000'` y `legajo_staff = 'SUP-0001'` cuando `createsuperuser` crea una cuenta por CLI; al ser ambos campos `unique=True` (`usuarios/models.py:55, 79`), la creación de un segundo superusuario por consola fallará sistemáticamente.
3. **Pérdida del contexto institucional en `/espacios/` (`catalogo_espacios`):**
   - `espacios/views.py:26-29` renderiza `'base/landing.html'` enviando solo `{'espacios': espacios}` y omitiendo `'empresa'`. Al navegar a `/espacios/`, la portada ignora la configuración editada por el Superadministrador y cae en los textos estáticos por defecto (`templates/base/landing.html:32-47`).
4. **Reactivación silenciosa de configuración empresarial inactiva:**
   - `base/views.py:26-29` (`_obtener_o_inicializar_empresa`) fuerza `empresa_existente.activa = True` si la única fila existente fue desactivada deliberadamente, reactivándola al guardar en `editar_bienvenida`.
5. **Rechazo de franjas que finalizan exactamente a las `00:00` hs:**
   - En `peticiones/models.py:155-161`, `hora_fin` devuelve `None` cuando `fin.date() != self.fecha_solicitada` (por ejemplo, de `22:00` a `00:00`), provocando que `validar_horario_dentro_de_atencion` (`peticiones/validadores.py:49`) rechace siempre reservas que concluyan a medianoche pese a que `horas` admite hasta `24` (`peticiones/models.py:101`).
6. **Código muerto y redirección defectuosa en Mixins de `usuarios/decorators.py`:**
   - `NivelAdministradorRequiredMixin` y `NivelSuperadministradorRequiredMixin` (`usuarios/decorators.py:82-131`) no se utilizan en ninguna vista; además, `NivelSuperadministradorRequiredMixin.handle_no_permission` (`usuarios/decorators.py:125-131`) redirige a un Usuario Nivel 1 autenticado hacia `usuarios:acceso_usuario` en vez de `usuarios:panel_usuario`.
7. **Dependencia implícita de Django 5.1+ en plantillas:**
   - `templates/peticiones/dashboard_admin.html:326` y `:415` usan el tag nativo `{% querystring %}` (incorporado en Django 5.1), coexistiendo con el template tag propio `{% url_pagina %}` (`peticiones/templatetags/paginacion.py:9-13`), lo que romperá la plantilla en entornos Django 4.2 LTS o 5.0.
8. **Problemas de contraste visual sobre tema oscuro (`data-bs-theme="dark"`):**
   - `templates/base.html:3` declara tema oscuro global, pero `templates/peticiones/dashboard_admin.html:176` aplica `text-dark` fijo sobre fondo de tabla y `templates/usuarios/confirmar_eliminar_usuario.html:23` aplica `bg-light` sin forzar texto oscuro, comprometiendo la legibilidad.
