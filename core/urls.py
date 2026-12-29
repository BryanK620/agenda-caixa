from django.urls import path, register_converter
from . import publico, views

class Tipo:
    regex = "clientes|profissionais|servicos"
    def to_python(self, v): return v
    def to_url(self, v): return v
register_converter(Tipo, "tipo")

urlpatterns = [
    path("agendar/", publico.agendar, name="agendar"),
    path("reserva/<str:token>/", publico.reserva, name="reserva"),
    path("", views.dashboard, name="dashboard"),
    path("calendario/", views.calendario, name="calendario"),
    path("agenda/<int:pk>/ver/", views.detalhe, name="detalhe"),
    path("caixa/", views.caixa, name="caixa"),
    path("agenda/novo/", views.agendamento_form, name="novo"),
    path("agenda/<int:pk>/", views.agendamento_form, name="editar"),
    path("agenda/<int:pk>/status/", views.mudar_status, name="status"),
    path("<tipo:tipo>/", views.lista, name="lista"),
    path("<tipo:tipo>/novo/", views.cadastro_form, name="cadastro_novo"),
    path("<tipo:tipo>/<int:pk>/", views.cadastro_form, name="cadastro_editar"),
]
