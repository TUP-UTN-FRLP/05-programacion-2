from django.urls import path
from canchas import views

app_name = "canchas"

urlpatterns = [
    path("", views.cancha_lista, name="lista"),
    path("nueva/", views.cancha_crear, name="crear"),
    path("<int:pk>/", views.cancha_detalle, name="detalle"),
    path("<int:pk>/editar/", views.cancha_editar, name="editar"),
    path("<int:pk>/eliminar/", views.cancha_eliminar, name="eliminar"),
]
