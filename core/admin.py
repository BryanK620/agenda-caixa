from django.contrib import admin
from .models import Agendamento, Cliente, Profissional, Servico, Expediente
admin.site.register([Cliente, Profissional, Servico, Agendamento, Expediente])
