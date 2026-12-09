from django.urls import path

from . import views

app_name = "cancha"

urlpatterns = [
    path("", views.CanchaList.as_view(), name="lista"),
    path("nueva/", views.CanchaCreate.as_view(), name="crear"),
    path("<int:pk>/", views.CanchaDetail.as_view(), name="detalle"),
    path("<int:pk>/editar/", views.CanchaUpdate.as_view(), name="editar"),
    path("<int:pk>/eliminar/", views.CanchaDelete.as_view(), name="eliminar"),
]
