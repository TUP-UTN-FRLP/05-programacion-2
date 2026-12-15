from django.urls import path

from . import views

# app_name permite escribir en las plantillas {% url 'turnos:lista' %}
app_name = 'turnos'

urlpatterns = [
    path('', views.TurnoListView.as_view(), name='lista'),
    path('agenda/', views.AgendaView.as_view(), name='agenda'),
    path('reservar/', views.ReservarView.as_view(), name='reservar'),
    path('<int:pk>/', views.TurnoDetailView.as_view(), name='detalle'),
    path('<int:pk>/cancelar/', views.CancelarTurnoView.as_view(), name='cancelar'),
    path('semana/', views.AgendaSemanaView.as_view(), name='semana'),
    path('guardia/', views.GuardiaView.as_view(), name='guardia'),

]