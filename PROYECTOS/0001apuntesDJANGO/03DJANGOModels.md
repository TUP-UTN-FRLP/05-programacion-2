# Apunte general: Modelos en Django

Proyecto de referencia: **BANCO**

Este apunte resume los conceptos de modelos que usamos en el proyecto: tipos de campos, parámetros, tipos de borrado, tablas intermedias, manejo de la ID, UUID, `Meta` y `__str__`.

---

## 1. Qué es un modelo

Un modelo es una clase de Python que representa una tabla de la base de datos:

- Cada **clase** es una tabla.
- Cada **atributo** que es un campo es una columna.
- Cada **objeto** (instancia) es una fila.

```python
from django.db import models


class Cliente(models.Model):
    nombre = models.CharField(max_length=100)
```

Después de crear o cambiar un modelo:

```bash
python manage.py makemigrations
python manage.py migrate
```

`makemigrations` genera el archivo de cambios. `migrate` lo aplica a la base.

---

## 2. Tipos de campos

| Campo | Para qué sirve | Ejemplo en BANCO |
|---|---|---|
| `CharField` | Texto corto. Exige `max_length` | `nombre`, `numero` de cuenta, `dni` |
| `TextField` | Texto largo sin límite fijo | Observaciones |
| `EmailField` | Texto validado como correo | `email` del titular |
| `IntegerField` | Número entero | `edad` |
| `DecimalField` | Número con decimales exactos (dinero) | `saldo`, `tasa_interes_anual` |
| `FloatField` | Número decimal aproximado | No usar para dinero |
| `BooleanField` | Verdadero o falso | `activo`, `es_principal` |
| `DateField` | Solo fecha | `fecha_alta` |
| `DateTimeField` | Fecha y hora | `fecha_suspension` |
| `UUIDField` | Identificador único universal | Clave primaria alternativa |
| `ForeignKey` | Relación muchos a uno | `Movimiento.cuenta` |
| `OneToOneField` | Relación uno a uno | `Domicilio.titular` |
| `ManyToManyField` | Relación muchos a muchos | `Cuenta.titular` |

> **Regla para dinero:** usar `DecimalField`. `FloatField` acumula errores de redondeo.

```python
saldo = models.DecimalField(max_digits=12, decimal_places=2, default=0)
```

---

## 3. Parámetros de los campos

| Parámetro | Qué hace |
|---|---|
| `max_length` | Largo máximo del texto. Obligatorio en `CharField` |
| `max_digits` / `decimal_places` | Cantidad total de dígitos y de decimales en `DecimalField` |
| `default` | Valor que toma el campo si no se carga |
| `null` | Permite `NULL` en la base de datos |
| `blank` | Permite dejar vacío en formularios y admin |
| `unique` | No puede repetirse en la tabla |
| `primary_key` | Marca el campo como clave primaria |
| `editable` | `False` lo oculta de formularios y admin |
| `auto_now_add` | Guarda la fecha al crear. No se puede editar |
| `auto_now` | Guarda la fecha en cada cambio |
| `choices` | Lista fija de opciones |
| `db_index` | Crea un índice para búsquedas más rápidas |
| `verbose_name` | Nombre legible en formularios y admin |
| `help_text` | Texto de ayuda debajo del campo |
| `validators` | Funciones extra de validación |

### `null` frente a `blank`

Son dos cosas distintas:

- **`null=True`**: la base guarda `NULL`. Es un tema de base de datos.
- **`blank=True`**: el formulario acepta el campo vacío. Es un tema de validación.

Para textos, Django recomienda `blank=True` sin `null=True`: el vacío se guarda como cadena vacía `''`.

En el proyecto, el CUIL es así:

```python
cuil = models.CharField(max_length=11, unique=True, null=True, blank=True)
```

- `null=True` permite a las personas cargadas antes de este campo quedar sin CUIL.
- `unique=True` impide dos personas con el mismo CUIL. Varias filas con `NULL` no chocan.
- El formulario exige el CUIL igual, con `required=True`.

### `auto_now_add` y `auto_now`

```python
fecha_alta = models.DateField(auto_now_add=True)
```

`auto_now_add` completa la fecha al crear. Por eso en el admin aparece como solo lectura.

### `choices`

```python
ESTADOS = [('A', 'Activo'), ('S', 'Suspendido')]
estado = models.CharField(max_length=1, choices=ESTADOS, default='A')
```

El primer valor es el que se guarda. El segundo es el que se muestra.

---

## 4. Tipos de borrado: `on_delete`

`on_delete` indica qué pasa con los objetos relacionados cuando se borra el objeto del otro lado. Es obligatorio desde Django 2.0.

| Opción | Qué hace | Cuándo usarla |
|---|---|---|
| `CASCADE` | Borra también los objetos relacionados | Datos que no tienen sentido sin el padre. Ejemplo: el `Domicilio` de un titular |
| `PROTECT` | Impide borrar si hay relacionados. Lanza `ProtectedError` | Historial que no debe perderse. Ejemplo: `Movimiento` de una cuenta |
| `SET_NULL` | Pone el campo en `NULL` | La relación es opcional. Requiere `null=True` |
| `SET_DEFAULT` | Pone el valor por defecto | Hay un valor de reemplazo |
| `DO_NOTHING` | No hace nada. Puede romper la integridad | Casi nunca. Solo con control manual |
| `RESTRICT` | Impide borrar, con reglas más estrictas que `PROTECT` | Casos avanzados |

```python
cuenta = models.ForeignKey(Cuenta, on_delete=models.PROTECT, related_name='movimientos')
titular = models.OneToOneField('titulares.Titular', on_delete=models.CASCADE, related_name='domicilio')
```

### Borrado lógico

No es una opción de Django. Es un patrón que nosotros elegimos:

- No se llama a `delete()`.
- Se marca el registro: `activo = False` y `fecha_suspension = timezone.now()`.
- El registro sigue en la base y sigue relacionado con sus datos.

```python
def suspender(self):
    self.activo = False
    self.fecha_suspension = timezone.now()
    self.save(update_fields=['activo', 'fecha_suspension'])
```

**Cuándo conviene:** en un banco, un titular o una cuenta no debe desaparecer. El historial y las auditorías dependen de esos datos.

---

## 5. Relaciones y tablas intermedias

### Cuándo usar cada relación

- **`ForeignKey`:** un objeto pertenece a uno solo. Muchos movimientos pertenecen a una cuenta.
- **`OneToOneField`:** cada objeto tiene exactamente uno. Cada titular tiene un domicilio.
- **`ManyToManyField`:** muchos de un lado se relacionan con muchos del otro. Una cuenta tiene varios titulares, y un titular tiene varias cuentas.

### Tabla intermedia (`through`)

Un `ManyToManyField` simple crea una tabla intermedia automática, sin campos propios. Cuando la relación necesita datos extra, se usa un modelo propio con `through`:

```python
class Cuenta(models.Model):
    titular = models.ManyToManyField('titulares.Titular',
                                     through='Titularidad',
                                     related_name='cuentas')


class Titularidad(models.Model):
    cuenta = models.ForeignKey(Cuenta, on_delete=models.PROTECT,
                               related_name='titularidades')
    titular = models.ForeignKey('titulares.Titular', on_delete=models.PROTECT,
                                related_name='titularidades')
    fecha_alta = models.DateField(auto_now_add=True)
    es_principal = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['cuenta', 'titular'],
                                    name='uniq_cuenta_titular'),
        ]
```

### Cuándo poner una tabla intermedia

Ponerla cuando:

- La relación tiene datos propios. Acá: `fecha_alta`, `es_principal`.
- Se necesita controlar el borrado de cada lado (`on_delete` en la intermedia).
- Se necesita una restricción sobre el par, como que no se repita.
- Se quiere auditar la relación.

No hace falta cuando la relación es solo "está relacionado con", sin datos.

### Consecuencias en el admin

Con `through` propio, el campo `ManyToManyField` deja de aparecer en el formulario del admin. La relación se edita con un **inline** (`TabularInline`).

---

## 6. Clave primaria y manejo de la ID

Si no se declara una clave primaria, Django agrega solo este campo:

```python
id = models.AutoField(primary_key=True)  # en versiones nuevas: BigAutoField
```

Es un entero que crece solo: 1, 2, 3...

Para usar otro campo como clave, se marca `primary_key=True`:

```python
dni = models.CharField(max_length=8, primary_key=True)
```

> **Regla:** solo puede haber una clave primaria por modelo. Si se marca otra, Django deja de crear `id`.

### Herencia multitabla y la ID

En `Titular` → `PersonaFisica`, Django crea una tabla para cada modelo. La hija tiene una OneToOne automática hacia el padre, con el mismo `pk`. Por eso `PersonaFisica.objects.get(pk=5)` y `Titular.objects.get(pk=5)` apuntan a la misma persona.

### Cómo se usa la ID

- `objeto.pk` es la clave, sea cual sea su nombre.
- `objeto.id` funciona solo si la clave se llama `id`.
- En URLs: `path('<int:pk>/', vista)`.

---

## 7. UUID

Un UUID es un identificador de 128 bits, casi imposible de repetir, que no depende de un contador.

Cuándo conviene:

- Cuando el identificador aparece en una URL pública y no debe adivinarse (`/cuenta/3f2a.../`).
- Cuando se generan datos en varios sistemas y no se pueden coordinar los números.
- Cuando no se quiere revelar cuántos registros hay.

Cómo se agrega:

```python
import uuid
from django.db import models


class Operacion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    monto = models.DecimalField(max_digits=12, decimal_places=2)
```

- `default=uuid.uuid4` genera un UUID nuevo al crear. Sin paréntesis: se pasa la función.
- `primary_key=True` lo convierte en la clave.
- `editable=False` evita que aparezca en formularios y admin.

Para una cuenta del proyecto, el número ya se genera con `secrets` en `generar_numero_cuenta()`. Eso es un identificador legible para el usuario. El UUID es para la clave interna o para URLs que no deban ser adivinables.

---

## 8. `Meta`

`class Meta` es la configuración del modelo. No es un campo y no crea columnas.

```python
class Cuenta(models.Model):
    numero = models.CharField(max_length=14, unique=True)

    class Meta:
        verbose_name = 'cuenta'
        verbose_name_plural = 'cuentas'
        ordering = ['numero']
```

| Opción | Qué hace |
|---|---|
| `verbose_name` | Nombre singular legible en el admin |
| `verbose_name_plural` | Nombre plural legible en el admin |
| `ordering` | Orden por defecto. `'-id'` es descendente |
| `db_table` | Nombre de la tabla en la base |
| `constraints` | Restricciones a nivel de base de datos, como `UniqueConstraint` |
| `indexes` | Índices compuestos |
| `abstract = True` | El modelo no crea tabla. Sirve de base para otros |
| `permissions` | Permisos personalizados |

> **Importante:** en herencia multitabla, la `Meta` del padre no se hereda. Cada hijo repite la suya.

> **Nota:** `unique_together` es la forma antigua. Hoy se usa `UniqueConstraint` dentro de `constraints`.

---

## 9. `__str__`

`__str__` define cómo se muestra el objeto como texto. Django lo usa en:

- El admin (listados, selectores, títulos).
- La consola (`shell`).
- Las plantillas (`{{ cuenta }}`).

```python
class Cuenta(models.Model):
    numero = models.CharField(max_length=14, unique=True)

    def __str__(self):
        return f'Cuenta {self.numero}'
```

Sin `__str__` se ve algo como `Cuenta object (1)`.

En BANCO, `Titular.__str__` consulta primero si es persona física o jurídica, y muestra el DNI o el CUIT. Así el buscador del admin muestra datos útiles.

> **Regla:** `__str__` debe devolver siempre texto, y no debe hacer consultas pesadas.

---

## 10. Resumen

- Un modelo es una tabla. Un campo es una columna.
- Elegir el tipo de campo según el dato. Dinero: `DecimalField`.
- `null` es base de datos, `blank` es formulario.
- `on_delete` define qué pasa con lo relacionado. `PROTECT` protege el historial.
- Borrado lógico: marcar y guardar la fecha, no borrar.
- Tabla intermedia (`through`) cuando la relación tiene datos propios.
- La clave es `id` por defecto. Un `UUIDField` con `primary_key=True` la reemplaza.
- `Meta` configura el modelo. `__str__` define cómo se muestra.
