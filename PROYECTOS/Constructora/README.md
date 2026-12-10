# Limay Desarrollos — Gestión de Obra y Portal de Compradores - Ringuelet Emilia y Soto Elio

Aplicación web desarrollada en **Django** para la cátedra **Programación II (UTN)** que centraliza la gestión de edificios, unidades, compradores, avances de obra y pagos de una constructora, brindando transparencia en tiempo real a los compradores de unidades en pozo.

## Qué problema soluciona

En la venta de departamentos en pozo, la administración suele manejar planillas desconectadas (avances físicos por un lado, contratos y recibos por otro), con riesgo de sobrescribir datos sensibles, mientras los compradores no tienen visibilidad clara de cuánto avanzó su departamento frente a lo que llevan abonado.

Este sistema centraliza toda la operación en una única base de datos relacional y ofrece:
* **Trazabilidad e integridad:** bloquea datos de identidad del comprador y condiciones contractuales una vez cerrada la adjudicación, impide retroceder porcentajes de avance ya certificados y conserva edificios finalizados en modo solo lectura (`Archivado`).
* **Transparencia en tiempo real:** cada comprador accede mediante un enlace único (`UUID`) a su unidad para consultar el avance físico, el estado de sus cuotas y sus comprobantes sin exponerse datos internos de administración.

## Características principales

* **Obras y unidades (`obras`):** gestión de edificios y departamentos con plano, buscador por edificio/unidad/titular, estado de cuotas (`pagadas/totales`), cálculo de avance ponderado por rubros (*Obra gris* 40%, *Instalaciones* 25%, *Interior* 20%, *Terminaciones* 15%), pase automático a *Finalizado* al 100% y borrado lógico en modo solo lectura (*Archivado*).
* **Padrón y contratos (`usuarios` y `obras`):** registro de compradores con soporte Unicode completo, filtros de búsqueda, protección de identidad y baja ante unidades adjudicadas, filtros por edificio y unidad en contratos y confirmación modal para acciones críticas.
* **Pagos y portal del comprador (`portal`):** registro de cuotas con comprobantes reales y vista pública por enlace único (`UUID`) con grilla de cuotas, descarga de recibos, gráfico de líneas temporal (*avance de obra vs. avance de pago*) y plano con llenado semitransparente según el avance de la unidad.

## ¿Por qué se usa Pillow?

Django requiere la librería **Pillow** para trabajar con campos `ImageField` como `Unidad.plano_imagen`: permite validar que los archivos subidos sean imágenes reales (PNG/JPG), procesar sus dimensiones/metadatos de forma segura y servir los planos de cada departamento en `media/planos/`.

## Puesta en marcha rápida

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install django pillow
Copy-Item .env.example .env
cd constructora
python manage.py migrate
python manage.py runserver
```