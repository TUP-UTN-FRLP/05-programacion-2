# TUP13 - Nubia Solutions · PatitasVet

Sistema web de gestión veterinaria desarrollado con Django. Permite administrar dueños, mascotas, turnos, urgencias, consultas médicas e historias clínicas con control de acceso por roles.

### Integrantes
* **Castro Sánchez, Liliana** (37099) — `sanchezlylyana`
* **Gronda, Anabella** (36718) — `AnaGronda`
* **Monlezún, Neilen** (36734) — `NeilenC`
* **Zoppoli, Luciano** (37105) — `luchozoppo`

---

## Instalación rápida

Requisitos: **Python 3.12+** y **Git**.

```powershell
# 1. Clonar e ingresar al proyecto
git clone <URL-DEL-REPO>
cd 05-programacion-2/PROYECTOS/VETERINARIA

# 2. Crear y activar entorno virtual
python -m venv venv
venv\Scripts\activate

# 3. Instalar dependencias y preparar base de datos
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser

# 4. (Opcional) Cargar datos iniciales de prueba y levantar servidor
python manage.py cargar_veterinarios
python manage.py cargar_veterinarios --clave MiClave123
python manage.py cargar_duenios_mascotas
python manage.py runserver

Abrir en el navegador: `http://127.0.0.1:8000/`

---

## Roles y permisos

| Rol | Alta y acceso | Qué puede hacer en el sistema | Panel `/admin/` |
| :--- | :--- | :--- | :---: |
| **Dueño** (`PersonaFisica`) | Se carga en **Dueños** y se habilita su portal desde `/admin/` | Ver sus mascotas, historia clínica, reservar y cancelar sus turnos pendientes | ❌ No |
| **Personal — Veterinario** (`is_staff` + `veterinario`) | Se carga directo desde **Veterinarios** (crea su usuario automáticamente) | Gestión operativa de la clínica, agenda, atención de consultas del día, vacunas/tratamientos e historias clínicas | ❌ No |
| **Personal — Recepción** (`is_staff`) | Se crea desde `/admin/` > **Usuarios** marcando *Es staff* | Gestión de dueños, mascotas, especies/razas, turnos, agenda semanal y registro de urgencias | ❌ No |
| **Superusuario** (`is_superuser`) | Por consola (`createsuperuser`) | Acceso total al sistema web y administración completa de usuarios y catálogos | ✅ Sí |

Se inicia sesión con el **DNI** (o nombre de usuario para cuentas de administración). Las cuentas generadas desde la veterinaria exigen el cambio de contraseña en el primer ingreso.

---

## Funcionalidades principales

* **Dueños y Mascotas:** Gestión de personas físicas (con acceso al portal) y jurídicas (instituciones/refugios como responsables principales), co-titularidad de mascotas, suspensión de clientes y catálogo de especies y razas.
* **Turnos y Urgencias:** Agenda horaria de lunes a sábado en bloques fijos (al cancelar un turno pendiente, su horario vuelve a quedar libre), filtro por estado y urgencias, y registro inmediato de urgencias fuera de grilla.
* **Consultas e Historia Clínica:** Carga de diagnósticos, importes, vacunas aplicadas (con alerta de refuerzos próximos a vencer), tratamientos y consulta directa de la historia clínica de la mascota.

---

## Estructura del proyecto

* `config/`: Configuración general, rutas principales e inicio por rol.
* `accesos/`: Autenticación, cambio obligatorio de clave y control de permisos.
* `duenios/` y `mascotas/`: Gestión de clientes, especies, razas y mascotas.
* `veterinarios/`: Gestión de profesionales matriculados y carga inicial desde CSV.
* `turnos/`: Agenda horaria, reservas, cancelaciones y registro de urgencias.
* `consultas/`: Registro clínico de atenciones, vacunas, tratamientos y vencimientos.
* `portal/`: Ficha e historia clínica de mascotas.

## Tests

```powershell
python manage.py test
```

<!-- ------------------------------------------------- -->

## Carga masiva de datos iniciales

La base arranca vacía. Los siguientes comandos cargan datos de ejemplo desde archivos CSV.
Se pueden correr varias veces sin duplicar registros.

1. **Especies y razas** (desde `mascotas/data/especies.csv` y `mascotas/data/razas.csv`):

   ```powershell
   python manage.py cargar_especies_razas
   ```

   Carga 5 especies (Canino, Felino, Ave, Roedor, Reptil) y 26 razas.

2. **Veterinarios** (desde `veterinarios/data/veterinarios.csv`):


   ```
   ## python manage.py cargar_veterinarios
   ```

   Crea cada veterinario junto con su cuenta de usuario (`is_staff=True`, DNI como
   nombre de usuario). Las contraseñas generadas se muestran una sola vez en la terminal.

   Para poner la misma contraseña a todos:

   ```powershell
   python manage.py cargar_veterinarios --clave MiClave123
   ```

Los dos comandos aceptan `--simular` para ver qué harían sin guardar nada, y se les
puede pasar un archivo distinto con `--archivo` (veterinarios) o `--especies`/`--razas`
(especies y razas).

### Primeros pasos manuales

3. En **Dueños**, cargar una persona física y agregarle una mascota.
4. Para que ese dueño pueda entrar, ir a `/admin/` > **Personas físicas**, seleccionarla y
   usar la acción **Crear acceso al portal**. La contraseña temporal se muestra una sola vez.

## Tipos de usuario

| Usuario | Qué puede hacer | Panel `/admin/` |
|---------|-----------------|-----------------|
| Dueño (usuario común) | Mis mascotas, historia clínica, sacar turno y ver o cancelar sus turnos | No |
| Personal (`is_staff`) | Dueños, especies, razas, listado de veterinarios, todos los turnos y consultas | No |
| Superusuario | Todo lo del personal, y crear y editar veterinarios | Sí |

Se inicia sesión con el DNI. Un superusuario con otro nombre de usuario entra por el enlace
**Ingreso de administrador** del login. Los dueños no se registran solos: la veterinaria les crea la cuenta desde
`/admin/` (Personas físicas → casilla o acción **Crear acceso al portal**). El sistema genera
una contraseña temporal que se muestra una sola vez y el dueño la cambia al primer ingreso.

## Apps

| Carpeta | Contenido |
|---------|-----------|
| `config/`       | Settings, urls y página de inicio |
| `accesos/`      | Login, alta de accesos desde administración, cambio de contraseña, permisos por tipo de usuario |
| `duenios/`      | Alta, edición y suspensión de dueños |
| `mascotas/`     | Especies, razas y mascotas |
| `veterinarios/` | Listado con búsqueda, alta, edición y carga masiva de veterinarios |
| `turnos/`       | Agenda, reserva y cancelación de turnos |
| `consultas/`    | Registro de consultas, vacunas y tratamientos |
| `portal/`       | Mis mascotas e historia clínica |

Las reglas que involucran varios pasos están en el `servicios.py` de cada app; las de un
solo dato, en los modelos, formularios y validadores.

## Entidades

| Entidad | Descripción |
|---------|-------------|
| `Duenio` | Base de todos los dueños: contacto y estado (activo o suspendido) |
| `PersonaFisica` / `PersonaJuridica` | Tipos de dueño. Solo la persona física puede tener cuenta |
| `Especie`, `Raza` | Cada raza pertenece a una especie |
| `Mascota` | Pertenece a una raza y puede tener varios dueños |
| `MascotaDuenio` | Une mascotas y dueños e indica el responsable principal |
| `Veterinario` | Con cuenta de usuario opcional |
| `Turno` | Mascota, veterinario, fecha y hora, motivo y estado |
| `Consulta` | Diagnóstico e importe de un turno atendido |
| `Vacuna`, `VacunaAplicada` | Catálogo de vacunas y las aplicadas en cada consulta |
| `Medicamento`, `Tratamiento` | Catálogo de medicamentos y lo indicado en cada consulta |
| `PerfilSeguridad` | Datos de seguridad de cada usuario de Django |

## Reglas de negocio

**Dueños**
- El DNI tiene 7 u 8 dígitos y no se repite.
- El CUIT/CUIL tiene 11 dígitos, con dígito verificador válido, y no se repite.
- El teléfono tiene entre 8 y 15 dígitos; se admiten espacios y guiones, y se guarda sin ellos.
- Suspender exige fecha y motivo. A un dueño suspendido no se le agregan mascotas.

**Mascotas**
- No se repiten especies, ni razas dentro de una especie (sin distinguir mayúsculas).
- La fecha de nacimiento no puede ser futura y el peso tiene que ser mayor que 0.
- El microchip es opcional y no se repite.
- Hay un solo responsable principal por mascota.

**Turnos**
- Se atiende de 9 a 18, en bloques de 60 minutos. La agenda no permite elegir domingos.
- No se reservan turnos en el pasado ni para mascotas inactivas.
- Un veterinario no puede tener dos turnos en el mismo horario. Un turno cancelado
  sigue ocupando su bloque.
- Solo se cancela un turno pendiente. El personal puede hacerlo siempre; el dueño, solo los
  de sus mascotas y hasta 24 horas antes.
- Un turno atendido o cancelado no cambia de estado.

**Consultas**
- Se registra una por turno, cuando el turno está pendiente y ya llegó su hora.
- El importe es mayor que 0. Al guardarla, el turno pasa a atendido.
- La fecha de refuerzo de una vacuna es posterior a la consulta. Hay un listado de
  refuerzos que vencen en los próximos 30 días.

**Accesos**
- Las cuentas creadas por la veterinaria tienen que cambiar la contraseña al primer ingreso.
- Los intentos fallidos de inicio de sesión se cuentan, pero no bloquean la cuenta.

El horario y la duración de los turnos se cambian en `config/settings.py`
(`HORA_APERTURA_TURNOS`, `HORA_CIERRE_TURNOS`, `DURACION_TURNO_MINUTOS`).

