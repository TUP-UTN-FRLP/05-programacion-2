from django.urls import path

from . import views

app_name = 'consultas'

urlpatterns = [
    path('', views.ConsultaListView.as_view(), name='lista'),
    path('por-atender/', views.PorAtenderView.as_view(), name='por_atender'),
    path('turno/<int:turno_pk>/registrar/', views.RegistrarConsultaView.as_view(), name='registrar'),
    path('<int:pk>/', views.ConsultaDetailView.as_view(), name='detalle'),
    path('vacunas-por-vencer/', views.VacunasPorVencerView.as_view(), name='vacunas_por_vencer'),

]