from django.urls import path

from . import views

app_name = "tickets"

urlpatterns = [
    path("", views.listado, name="listado"),
    path("nuevo/", views.alta, name="alta"),
    path("<int:pk>/", views.detalle, name="detalle"),
    path("<int:pk>/comentar/", views.comentar, name="comentar"),
    path("<int:pk>/asignar/", views.asignar, name="asignar"),
    path("<int:pk>/resolver/", views.resolver, name="resolver"),
]
