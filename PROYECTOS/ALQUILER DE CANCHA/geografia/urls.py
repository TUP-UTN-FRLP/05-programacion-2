from django.urls import path

from . import views

app_name = "geografia"

urlpatterns = [
    # Pais
    path("pais/", views.PaisList.as_view(), name="pais_lista"),
    path("pais/nuevo/", views.PaisCreate.as_view(), name="pais_crear"),
    path("pais/<int:pk>/", views.PaisDetail.as_view(), name="pais_detalle"),
    path("pais/<int:pk>/editar/", views.PaisUpdate.as_view(), name="pais_editar"),
    path("pais/<int:pk>/eliminar/", views.PaisDelete.as_view(), name="pais_eliminar"),

    # Provincia
    path("provincia/", views.ProvinciaList.as_view(), name="provincia_lista"),
    path("provincia/nuevo/", views.ProvinciaCreate.as_view(), name="provincia_crear"),
    path("provincia/<int:pk>/", views.ProvinciaDetail.as_view(), name="provincia_detalle"),
    path("provincia/<int:pk>/editar/", views.ProvinciaUpdate.as_view(), name="provincia_editar"),
    path("provincia/<int:pk>/eliminar/", views.ProvinciaDelete.as_view(), name="provincia_eliminar"),

    # Ciudad
    path("ciudad/", views.CiudadList.as_view(), name="ciudad_lista"),
    path("ciudad/nuevo/", views.CiudadCreate.as_view(), name="ciudad_crear"),
    path("ciudad/<int:pk>/", views.CiudadDetail.as_view(), name="ciudad_detalle"),
    path("ciudad/<int:pk>/editar/", views.CiudadUpdate.as_view(), name="ciudad_editar"),
    path("ciudad/<int:pk>/eliminar/", views.CiudadDelete.as_view(), name="ciudad_eliminar"),

    # Sede
    path("sede/", views.SedeList.as_view(), name="sede_lista"),
    path("sede/nuevo/", views.SedeCreate.as_view(), name="sede_crear"),
    path("sede/<int:pk>/", views.SedeDetail.as_view(), name="sede_detalle"),
    path("sede/<int:pk>/editar/", views.SedeUpdate.as_view(), name="sede_editar"),
    path("sede/<int:pk>/eliminar/", views.SedeDelete.as_view(), name="sede_eliminar"),
    
    # usr sin loguin
    path("explorarsedes/", views.SedePublicaList.as_view(), name="sede_publica")
]
