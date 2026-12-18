from django.urls import path

from . import views

app_name = "oficina"

urlpatterns = [
    path("numeros/", views.numeros, name="numeros"),
    path("personal/", views.listar_empleados, name="listar_empleados"),
    path("personal/nuevo/", views.crear_empleado, name="crear_empleado"),
    path("personal/<int:pk>/", views.detalle_empleado, name="detalle_empleado"),
    path("personal/<int:pk>/editar/", views.editar_empleado, name="editar_empleado"),
    path("personal/<int:pk>/sueldo/", views.cambiar_sueldo, name="cambiar_sueldo"),
    path("personal/<int:pk>/acceso/", views.dar_acceso, name="dar_acceso"),
    path("personal/<int:pk>/baja/", views.baja_empleado, name="baja_empleado"),
    path("personal/<int:pk>/reactivar/", views.reactivar_empleado, name="reactivar_empleado"),
    path("gastos/", views.listar_gastos, name="listar_gastos"),
    path("gastos/nuevo/", views.crear_gasto, name="crear_gasto"),
    path("gastos/<int:pk>/editar/", views.editar_gasto, name="editar_gasto"),
    path("gastos/<int:pk>/anular/", views.anular_gasto, name="anular_gasto"),
    path("actividades/", views.actividades, name="actividades"),
    path("actividades/administrar/", views.administrar_actividades, name="administrar_actividades"),
    path("actividades/nueva/", views.crear_actividad, name="crear_actividad"),
    path("actividades/<int:pk>/editar/", views.editar_actividad, name="editar_actividad"),
    path("actividades/<int:pk>/lista/", views.lista_para_anotarse, name="lista_actividad"),
    path("actividades/<int:pk>/activar/", views.cambiar_actividad, name="cambiar_actividad"),
    path("promociones/", views.listar_promociones, name="listar_promociones"),
    path("promociones/nueva/", views.crear_promocion, name="crear_promocion"),
    path("promociones/<int:pk>/enviar/", views.enviar_promocion, name="enviar_promocion"),
    path("promociones/<int:pk>/quitar/", views.quitar_promocion, name="quitar_promocion"),
    path("mi-pagina/", views.mi_pagina, name="mi_pagina"),
    path("mi-pagina/fechas/nueva/", views.crear_fecha_especial, name="crear_fecha_especial"),
    path("mi-pagina/fechas/<int:pk>/editar/", views.editar_fecha_especial, name="editar_fecha_especial"),
    path("mi-pagina/fechas/<int:pk>/activar/", views.cambiar_fecha_especial, name="cambiar_fecha_especial"),
    path("caja/", views.caja, name="caja"),
    path("historial/", views.historial, name="historial"),
]
